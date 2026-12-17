# SPDX-License-Identifier: MIT
"""hydroc.core.gate: nothing runs until the machine is supported and its
firmware measured or accepted by the owner."""

import json
import os
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from types import SimpleNamespace
from unittest import mock

from hydroc.core.gate import (ASK, EXIT, IGNORE, IGNORE_ONCE, OPEN, UNCHECKED, UNSUPPORTED,
                              FirmwareGate)
from vendors.models import Detected, Firmware, FirmwareStatus

KEY = "acme/rocket/r1"


def open_gate(case: unittest.TestCase) -> None:
    """The server's gate, open, for tests of what runs past it."""
    from hydroc import server
    gate = FirmwareGate(lambda: detected())
    gate.start(lambda: None)
    p = mock.patch.object(server, "_gate", gate)
    p.start()
    case.addCleanup(p.stop)


def detected(ec="base", bios="base", *, running=Firmware("1.51", "B1"),
             machine=True) -> Detected:
    note = None if "unverified" not in (ec, bios) else "measured on EC 1.50."
    m = SimpleNamespace(name="Rocket 1",
                        firmware=FirmwareStatus(ec, bios, running, note))
    variant = SimpleNamespace(key=KEY, name="Rocket 1",
                              versions=lambda p: {"ec": "1.50", "bios": "B0"}[p])
    if not machine:
        return Detected(None, variant, "Rocket 1 is refused: no Rocket left.")
    return Detected(m, variant, "")


class Gate(unittest.TestCase):

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.path = os.path.join(self.dir, "state", "accepted-firmware.json")
        self.opened = []

    def gate(self, d: Detected) -> FirmwareGate:
        g = FirmwareGate(lambda: self.d, path=self.path)
        self.d = d
        g.start(lambda: self.opened.append(True))
        return g

    def test_measured_firmware_opens_at_once(self):
        g = self.gate(detected())
        self.assertEqual((g.status()["state"], g.held, self.opened), (OPEN, False, [True]))

    def test_unverified_firmware_asks_and_holds(self):
        g = self.gate(detected(ec="unverified"))
        st = g.status()
        self.assertEqual((st["state"], g.held, self.opened), (ASK, True, []))
        self.assertEqual(st["ask"]["running"], {"ec": "1.51"})
        self.assertEqual(st["ask"]["measured"], {"ec": "1.50"})
        self.assertIn("measured on EC 1.50", st["ask"]["note"])

    def test_ignore_once_opens_and_keeps_nothing(self):
        g = self.gate(detected(ec="unverified"))
        self.assertTrue(g.answer(IGNORE_ONCE)["ok"])
        self.assertEqual((g.held, self.opened), (False, [True]))
        self.assertFalse(os.path.exists(self.path))
        self.assertEqual(self.gate(detected(ec="unverified")).status()["state"], ASK)

    def test_ignore_is_kept_for_these_versions(self):
        g = self.gate(detected(ec="unverified"))
        g.answer(IGNORE)
        self.assertFalse(g.held)
        with open(self.path) as fh:
            self.assertEqual(json.load(fh), {KEY: {"ec": ["1.51"]}})
        # The next start opens on the same firmware ...
        self.assertEqual(self.gate(detected(ec="unverified")).status()["state"], OPEN)
        # ... and asks again on other firmware.
        other = detected(ec="unverified", running=Firmware("1.52", "B1"))
        self.assertEqual(self.gate(other).status()["state"], ASK)

    def test_each_unverified_part_must_be_accepted(self):
        self.gate(detected(ec="unverified")).answer(IGNORE)
        both = detected(ec="unverified", bios="unverified")
        self.assertEqual(self.gate(both).status()["ask"]["running"],
                         {"ec": "1.51", "bios": "B1"})

    def test_exit_stays_held(self):
        g = self.gate(detected(bios="unverified"))
        self.assertTrue(g.answer(EXIT)["ok"])
        self.assertEqual((g.held, self.opened), (True, []))

    def test_an_unknown_choice(self):
        g = self.gate(detected(bios="unverified"))
        self.assertFalse(g.answer("maybe")["ok"])
        self.assertTrue(g.held)

    def test_nothing_to_answer_when_open(self):
        self.assertFalse(self.gate(detected()).answer(IGNORE)["ok"])

    def test_an_unsupported_machine_says_why_and_never_asks(self):
        g = self.gate(detected(machine=False))
        st = g.status()
        self.assertEqual((st["state"], st["ask"], g.held), (UNSUPPORTED, None, True))
        self.assertIn("refused", st["why"])
        self.assertFalse(g.answer(IGNORE)["ok"])

    def test_a_fault_is_not_a_verdict(self):
        """A broken config, or a DMI match whose chassis couldn't be read yet."""
        g = self.gate(Detected(None, None, "the machine data in config/ is broken",
                               "hydroc-16.yaml: bad", checked=False))
        st = g.status()
        self.assertEqual((st["state"], g.held), (UNCHECKED, True))
        self.assertEqual(st["why"], "the machine data in config/ is broken: hydroc-16.yaml: bad")
        self.d = detected()
        self.assertEqual((g.status()["state"], self.opened), (OPEN, [True]))

    def test_a_pinned_machine_has_no_variant(self):
        d = detected(ec="unverified")
        g = self.gate(Detected(d.machine, None, "pinned by a test"))
        self.assertEqual(g.status()["ask"]["variant"], "Rocket 1")

    def test_unsupported_is_asked_again(self):
        """The machine can be unreadable for a moment at boot."""
        g = self.gate(detected(machine=False))
        self.d = detected()
        self.assertEqual(g.status()["state"], OPEN)
        self.assertEqual(self.opened, [True])

    def test_a_saved_file_that_isnt_ours(self):
        os.makedirs(os.path.dirname(self.path))
        with open(self.path, "w") as fh:
            fh.write("[1, 2")
        self.assertEqual(self.gate(detected(ec="unverified")).status()["state"], ASK)


class Cli(unittest.TestCase):
    """`hydroc apply` waits for the same answer."""

    def test_apply_is_held(self):
        from hydroc import cli
        with mock.patch.object(cli.machine, "current", return_value=detected(ec="unverified")), \
                self.assertLogs("hydroc.gate", "WARNING"), \
                self.assertRaisesRegex(SystemExit, "apply is held: measured on EC 1.50"):
            cli.check_gate()

    def test_apply_on_measured_firmware(self):
        from hydroc import cli
        with mock.patch.object(cli.machine, "current", return_value=detected()):
            cli.check_gate()


class Server(unittest.TestCase):
    """Held, the server answers the app and refuses every write."""

    def setUp(self):
        from hydroc import server
        self.server = server
        self.gate = FirmwareGate(lambda: detected(ec="unverified"), path=os.devnull + "/x")
        self.opened = []
        self.gate.start(lambda: self.opened.append(True))
        p = mock.patch.object(server, "_gate", self.gate)
        p.start()
        self.addCleanup(p.stop)
        self.srv = server.Server(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def post(self, route, body):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.srv.server_address[1]}{route}",
            data=json.dumps(body).encode(), method="POST",
            headers={"Content-Type": "application/json",
                     self.server.apitoken.HEADER: self.server._tokens.token})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def test_a_write_is_refused_while_held(self):
        with self.assertLogs("hydroc.server", "WARNING"):
            code, body = self.post("/api/apply", {"settings": {}})
        self.assertEqual((code, body["held"]), (423, True))

    def test_the_answer_opens_it(self):
        with self.assertLogs("hydroc.gate", "WARNING"):
            code, body = self.post("/api/gate", {"choice": IGNORE_ONCE})
        self.assertEqual((code, body["state"], self.opened), (200, OPEN, [True]))


if __name__ == "__main__":
    unittest.main()
