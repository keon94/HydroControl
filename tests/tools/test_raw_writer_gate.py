"""The scripts under tools/ that write the EC without vendors.chassis.uniwill.ec.

vendors/chassis/uniwill/ec.py refuses writes the current model does not allow. A script that
sends ECRW, WKBC or a WMI write through /proc/acpi/call itself goes around
that check, and every such script under tools/ was written against the G1.
These tests hold each of them to one rule: no write until the EC's project ID
says G1.
"""

import ast
import glob
import os
import unittest
from unittest import mock

from tests import REPO_ROOT, load_script

# The names a raw write is built from. WMBC both reads and writes, so a
# function only counts when it also builds the "write" function code.
_ALWAYS_WRITES = {"ECRW", "WKBC"}


def _names(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def _writes(fn):
    names = _names(fn)
    if names & _ALWAYS_WRITES:
        return True
    return "WMBC" in names and any(
        isinstance(n, ast.Constant) and n.value == "write" for n in ast.walk(fn))


def _first_line(fn, pred):
    lines = [n.lineno for n in ast.walk(fn) if isinstance(n, ast.Call) and pred(n)]
    return min(lines) if lines else None


def _is_gate(call):
    return isinstance(call.func, ast.Name) and call.func.id == "refuse_unless_g1"


def _is_acpi_call(call):
    return isinstance(call.func, ast.Name) and call.func.id == "_call"


def raw_writers():
    """{relpath: [function names]} for every function under tools/ that
    sends a raw EC write."""
    found = {}
    for path in sorted(glob.glob(os.path.join(REPO_ROOT, "tools", "**", "*.py"),
                                 recursive=True)):
        with open(path) as fh:
            tree = ast.parse(fh.read(), path)
        fns = [f.name for f in ast.walk(tree)
               if isinstance(f, ast.FunctionDef) and _writes(f)]
        if fns:
            found[os.path.relpath(path, REPO_ROOT)] = fns
    return found


# (relpath, function, args). The static test below fails if a new raw writer
# appears that is not listed here, so this list cannot quietly fall behind.
GATED = [
    ("tools/charge_path_probe.py", "ec_write", (0x07B9, 80)),
    ("tools/charge_path_probe.py", "wkbc_write", (0x07B9, 80)),
    ("tools/diagnostics/hydroc16_g1/ec_poke.py", "write", (0x0751, 0x20)),
    ("tools/diagnostics/hydroc16_g1/tdp_latch.py", "ec_write", (0x0783, 0x2D)),
    ("tools/diagnostics/hydroc16_g1/charge_ctrl_watch.py", "ec_write", (0x07B9, 80)),
    ("tools/diagnostics/hydroc16_g1/charge_profile_probe.py", "ec_write", (0x07A6, 0x20)),
    ("tools/diagnostics/hydroc16_g1/charge_profile_probe.py", "_wmi", (0x07A6, 0x20)),
]


class EveryRawWriterIsGated(unittest.TestCase):

    def test_the_list_is_complete(self):
        found = {(p, f) for p, fns in raw_writers().items() for f in fns}
        self.assertEqual(found, {(p, f) for p, f, _ in GATED},
                         "a raw EC writer under tools/ is not in GATED; give it "
                         "refuse_unless_g1() and list it here")

    def test_the_gate_comes_before_the_call(self):
        for path, fns in raw_writers().items():
            with open(os.path.join(REPO_ROOT, path)) as fh:
                tree = ast.parse(fh.read(), path)
            defs = {f.name: f for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)}
            self.assertIn("refuse_unless_g1", defs, path)
            for name in fns:
                with self.subTest(path=path, fn=name):
                    gate = _first_line(defs[name], _is_gate)
                    send = _first_line(defs[name], _is_acpi_call)
                    self.assertIsNotNone(gate, "never calls refuse_unless_g1()")
                    self.assertIsNotNone(send, "sends nothing through _call")
                    self.assertLess(gate, send, "writes before it checks")


def _fake_ec(project_id_reply):
    """A _call that answers ECRR with project_id_reply and records the rest."""
    sent = []

    def call(expr):
        if "ECRR" in expr:
            return project_id_reply
        sent.append(expr)
        return "{0,0,0,0}" if "WMBC" in expr else "0x0"
    return call, sent


class TheGateRefusesAnythingButAG1(unittest.TestCase):

    def _run(self, path, fn, args, reply):
        mod = load_script(path)
        call, sent = _fake_ec(reply)
        with mock.patch.object(mod, "_call", side_effect=call) as patched:
            try:
                getattr(mod, fn)(*args)
                refused = None
            except SystemExit as e:
                refused = str(e)
        return mod, sent, refused, patched

    def test_a_g2_is_refused_and_nothing_is_sent(self):
        for path, fn, args in GATED:
            with self.subTest(path=path, fn=fn):
                _, sent, refused, _ = self._run(path, fn, args, "0x1A")
                self.assertEqual(sent, [])
                self.assertIn("0x1A", refused)

    def test_an_unreadable_ec_is_refused(self):
        for path, fn, args in GATED:
            with self.subTest(path=path, fn=fn):
                _, sent, refused, _ = self._run(path, fn, args, "Error: AE_NOT_FOUND")
                self.assertEqual(sent, [])
                self.assertIn("unreadable", refused)

    def test_a_g1_writes_and_is_asked_once(self):
        for path, fn, args in GATED:
            with self.subTest(path=path, fn=fn):
                mod, sent, refused, patched = self._run(path, fn, args, "0x19")
                self.assertIsNone(refused)
                self.assertEqual(len(sent), 1)
                with mock.patch.object(mod, "_call", side_effect=_fake_ec("0x19")[0]) as again:
                    getattr(mod, fn)(*args)
                reads = [c for c in again.call_args_list if "ECRR" in c.args[0]]
                self.assertEqual(reads, [], "the project ID is read once per run")


if __name__ == "__main__":
    unittest.main()
