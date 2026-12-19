# SPDX-License-Identifier: MIT
"""The engine reaches vendors/ through vendors.loader and vendors.protocols,
and the records they hand back (vendors.models), only
(docs/declarative-vendors.md, "The engine"). Everything that knows a machine
stays behind those. vendors.compat knows nothing of machines: it fills in
what older Pythons lack.

Nor does the engine's code name a vendor, an EC register, a device ID or a
command word itself: those are config/'s and vendors/'s. Comments and
docstrings may explain; strings and numbers in the code may not.
"""

import ast
import io
import os
import re
import tokenize
import unittest

from tests import REPO_ROOT

ALLOWED = {"vendors", "vendors.loader", "vendors.protocols", "vendors.models",
           "vendors.compat"}
SHIM: dict[str, set[str]] = {}

# Words that name a vendor, a chassis or its devices.
VENDOR_WORDS = re.compile(r"uniwill|eluktronics|tongfang|INOU", re.I)
# A device's identity, written as a string: a USB vendor:product pair or a
# 128-bit UUID (a BLE service or characteristic). config/ holds those.
DEVICE_IDS = re.compile(
    r"\b[0-9a-f]{4}:[0-9a-f]{4}\b"
    r"|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)


def _machine_number(value: int) -> bool:
    """A hex number wide enough to be a register, a USB or HID ID or a
    command word. Bytes are protocol everywhere (evdev, EDID, Wayland), and
    an all-ones mask (0xFFFF) is arithmetic, not hardware."""
    return value >= 0x100 and value & (value + 1) != 0


def _docstrings(tree: ast.AST) -> set[int]:
    """ids of the string nodes that are docstrings."""
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef,
                             ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) \
                    and isinstance(first.value.value, str):
                out.add(id(first.value))
    return out


def machine_literals(src: str) -> set[str]:
    """Vendor names and device IDs in code strings, and hex numbers wider
    than a byte."""
    tree = ast.parse(src)
    docs = _docstrings(tree)
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) \
                and id(node) not in docs and (VENDOR_WORDS.search(node.value)
                                              or DEVICE_IDS.search(node.value)):
            found.add(node.value)
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.NUMBER and tok.string.lower().startswith("0x") \
                and _machine_number(int(tok.string, 16)):
            found.add(tok.string)
    return found


def vendor_imports(path: str) -> set[str]:
    with open(path, encoding="utf-8") as fh:
        tree = ast.parse(fh.read(), path)
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names if a.name.split(".")[0] == "vendors"}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module \
                and node.module.split(".")[0] == "vendors":
            if node.module == "vendors":
                found |= {f"vendors.{a.name}" for a in node.names}
            else:
                found.add(node.module)
    return found


class Boundary(unittest.TestCase):

    def test_engine_imports_only_the_loader_and_the_protocols(self):
        bad = []
        for top, _dirs, files in os.walk(os.path.join(REPO_ROOT, "engine")):
            for name in files:
                if not name.endswith(".py"):
                    continue
                path = os.path.join(top, name)
                rel = os.path.relpath(path, REPO_ROOT)
                extra = vendor_imports(path) - ALLOWED - SHIM.get(rel, set())
                if extra:
                    bad.append(f"{rel}: {', '.join(sorted(extra))}")
        self.assertEqual(bad, [])

    def test_engine_names_no_vendor_and_no_register(self):
        bad = []
        for top, _dirs, files in os.walk(os.path.join(REPO_ROOT, "engine")):
            for name in files:
                if not name.endswith(".py"):
                    continue
                path = os.path.join(top, name)
                rel = os.path.relpath(path, REPO_ROOT)
                with open(path, encoding="utf-8") as fh:
                    extra = machine_literals(fh.read())
                if extra:
                    bad.append(f"{rel}: {', '.join(sorted(extra))}")
        self.assertEqual(bad, [])

    def test_the_literal_check_sees_each_form(self):
        src = ('"""Docstrings may say Uniwill."""\n'
               "# so may comments: 0x0751\n"
               'X = "uniwill-laptop"\n'
               "REG = 0x0751\n"
               "MASK = 0xFF\n"
               "WORD = 0xFFFF\n"
               "USB = 0x048D\n"
               "HID = 0xC0094806\n"
               'KB = "048d:600b"\n'
               'TX = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"\n')
        self.assertEqual(machine_literals(src),
                         {"uniwill-laptop", "0x0751", "0x048D", "0xC0094806",
                          "048d:600b", "6e400002-b5a3-f393-e0a9-e50e24dcca9e"})

    def test_ui_imports_no_machine_knowledge(self):
        """The interfaces are clients of the daemon: what a machine is reaches
        them through engine, never from vendors/ directly. vendors.compat,
        which knows no machine, is the exception."""
        bad = []
        for tree in ("desktop", "api"):
            for top, _dirs, files in os.walk(os.path.join(REPO_ROOT, tree)):
                for name in files:
                    if name.endswith(".py"):
                        path = os.path.join(top, name)
                        if vendor_imports(path) - {"vendors.compat"}:
                            bad.append(os.path.relpath(path, REPO_ROOT))
        self.assertEqual(bad, [])

    def test_the_check_sees_each_form(self):
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as fh:
            fh.write("import vendors.chassis.uniwill.ec\n"
                     "from vendors.generic import uefi\n"
                     "from vendors import loader, chassis\n"
                     "from . import vendors\n")
        self.addCleanup(os.unlink, fh.name)
        self.assertEqual(vendor_imports(fh.name),
                         {"vendors.chassis.uniwill.ec", "vendors.generic",
                          "vendors.loader", "vendors.chassis"})


if __name__ == "__main__":
    unittest.main()
