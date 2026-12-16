# SPDX-License-Identifier: MIT
"""The SMU mailbox client (vendors/generic/ryzen_smu.py), against a stand-in
for ryzen_smu's sysfs directory that answers the way the module does: the
command file reads back the response of the last command written to it."""

import os
import struct
import tempfile
import unittest

from vendors.generic import ryzen_smu
from vendors.generic.ryzen_smu import Smu, SmuError


class FakeSmu(Smu):
    """Commands land in `sent`; `answers` maps (mailbox file, op) to a code."""

    def __init__(self, root, answers=None):
        super().__init__(root)
        self.answers = answers or {}
        self.sent: list[tuple] = []
        self._args = b""
        self._rsp: dict[str, int] = {}

    def _write(self, name, data):
        if name == "smu_args":
            self._args = data
            return
        op = struct.unpack("<I", data)[0]
        self.sent.append((name, op, struct.unpack("<6I", self._args)))
        self._rsp[name] = self.answers.get((name, op), ryzen_smu.OK)

    def _read(self, name, size):
        return struct.pack("<I", self._rsp[name])


class SmuTest(unittest.TestCase):

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        for f in ("smu_args", "mp1_smu_cmd", "rsmu_cmd"):
            open(os.path.join(self.dir, f), "w").close()
        with open(os.path.join(self.dir, "codename"), "w") as fh:
            fh.write("23\n")

    def test_available(self):
        self.assertEqual(Smu(self.dir).available(), (True, ""))
        os.remove(os.path.join(self.dir, "rsmu_cmd"))
        ok, why = Smu(self.dir).available()
        self.assertFalse(ok)
        self.assertIn("rsmu_cmd", why)
        self.assertIn("isn't loaded", Smu(self.dir + "-none").available()[1])

    def test_codename(self):
        self.assertEqual(Smu(self.dir).codename(), 23)

    def test_a_command_sends_its_arguments_padded(self):
        s = FakeSmu(self.dir)
        self.assertEqual(s.send("mp1", 0x5F, 100_000), ryzen_smu.OK)
        self.assertEqual(s.sent, [("mp1_smu_cmd", 0x5F, (100_000, 0, 0, 0, 0, 0))])

    def test_the_first_mailbox_that_knows_it_takes_it(self):
        s = FakeSmu(self.dir, {("mp1_smu_cmd", 0x5F): ryzen_smu.UNKNOWN_COMMAND})
        self.assertEqual(s.command((("mp1", 0x5F), ("rsmu", 0xCB)), 90_000), "rsmu")
        self.assertEqual([x[:2] for x in s.sent], [("mp1_smu_cmd", 0x5F), ("rsmu_cmd", 0xCB)])

    def test_a_refusal_stops_there(self):
        s = FakeSmu(self.dir, {("mp1_smu_cmd", 0x5F): 0xFA})
        with self.assertRaises(SmuError) as e:
            s.command((("mp1", 0x5F), ("rsmu", 0xCB)), 1)
        self.assertIn("invalid argument", str(e.exception))
        self.assertEqual(len(s.sent), 1)

    def test_bad_requests_send_nothing(self):
        s = FakeSmu(self.dir)
        for call in (lambda: s.send("hsmp", 1), lambda: s.send("mp1", 0x100),
                     lambda: s.send("mp1", 1, -1), lambda: s.send("mp1", 1, *range(7))):
            with self.assertRaises(ValueError):
                call()
        self.assertEqual(s.sent, [])

    def test_unreachable_is_an_smu_error(self):
        with self.assertRaises(SmuError):
            Smu(self.dir + "-none").send("mp1", 0x5F, 1)

    def test_the_real_files_round_trip(self):
        # A plain file reads back what was written: the op, as the response.
        self.assertEqual(Smu(self.dir).send("rsmu", 0x01), 0x01)
        with open(os.path.join(self.dir, "smu_args"), "rb") as fh:
            self.assertEqual(len(fh.read()), 24)


if __name__ == "__main__":
    unittest.main()
