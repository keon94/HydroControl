# SPDX-License-Identifier: MIT
"""The ACPI call path itself, below every register this project reads."""

import io
import unittest
from unittest import mock

from vendors.chassis.uniwill import ec as ec_mod


class ReplyTruncationTest(unittest.TestCase):
    """/proc/acpi/call hands back a fixed-size buffer.

    A short reply leaves the tail of a longer previous one after the null
    terminator, so the read comes back as '0x3e\\x00alled' -- 0x3e, then what
    is left of "not called". rstrip("\\x00") cannot help: the null is in the
    middle, not at the end.

    This surfaced reading a fan table and had been present the whole time.
    The class comment attributed "garbled replies" to EC flakiness and the
    6 ms pacing; some of them were this.

    It fails loudly rather than silently -- a residue leaves the string
    unparseable rather than plausibly wrong, so no recorded measurement is
    suspect -- but it fails reads that were fine.
    """

    def reply(self, text):
        """Drive the real EC._call with `text` as what the device returns.

        open() is patched rather than a temp file used, because _call opens
        the path for writing first -- on /proc/acpi/call that issues the
        call, but on an ordinary file it truncates the reply before the read.
        """
        ec = ec_mod.Transport("/dev/null")
        ec_mod.Transport._last_access = 0.0

        def fake_open(path, mode="r", *a, **k):
            return io.StringIO() if "w" in mode else io.StringIO(text)

        with mock.patch("builtins.open", fake_open):
            return ec._call("ignored")

    def test_a_residue_after_the_null_is_dropped(self):
        self.assertEqual(self.reply("0x3e\x00alled"), "0x3e")

    def test_a_clean_reply_is_unchanged(self):
        self.assertEqual(self.reply("0x50\x00"), "0x50")

    def test_whitespace_still_goes(self):
        self.assertEqual(self.reply("  0x50  \x00junk"), "0x50")

    def test_an_error_reply_survives_truncation(self):
        """read() dispatches on startswith('Error'); truncation must not eat
        the prefix or the error turns into an unparseable-reply report."""
        self.assertTrue(self.reply("Error: AE_NOT_FOUND\x00").startswith("Error"))

    def test_the_residue_case_now_parses_as_a_register(self):
        """The exact reply that broke a fan-table read on the hardware."""
        ec = ec_mod.Transport("/dev/null")
        ec_mod.Transport._last_access = 0.0

        def fake_open(path, mode="r", *a, **k):
            return io.StringIO() if "w" in mode else io.StringIO("0x3e\x00alled")

        with mock.patch("builtins.open", fake_open):
            self.assertEqual(ec.read(0x0F0D), 0x3E)

class _Memory(ec_mod.Transport):
    """EC RAM as a dict: what was written reads back."""

    def __init__(self, writable):
        super().__init__(writable=writable)
        self.ram, self.writes = {}, []

    def read(self, addr: int) -> int:
        return self.ram.get(addr, 0)

    def write(self, addr: int, value: int) -> None:
        if not self.may_write(addr):
            raise ec_mod.ECWriteRejected(self.refusal(addr))
        self.ram[addr] = value
        self.writes.append((addr, value))


class WriteTableTest(unittest.TestCase):
    REGS = {"t": {"addr": 0x0F00, "length": 4, "access": "rw"},
            "ro": {"addr": 0x0F10, "length": 4, "access": "ro"},
            "b": {"addr": 0x07C5, "access": "rw"}}

    def setUp(self):
        p = mock.patch.object(ec_mod.time, "sleep")
        p.start()
        self.addCleanup(p.stop)
        self.mem = _Memory(frozenset())
        self.ec = ec_mod.EC({}, self.REGS, self.mem)

    def test_writes_each_byte_that_differs_and_reads_back(self):
        self.mem.ram[0x0F01] = 7
        self.ec.write_table("t", bytes([1, 7, 3, 4]))
        self.assertEqual(self.ec.read("t"), bytes([1, 7, 3, 4]))
        self.assertEqual(self.mem.writes, [(0x0F00, 1), (0x0F02, 3), (0x0F03, 4)])

    def test_a_wrong_length_writes_nothing(self):
        with self.assertRaises(ec_mod.ECWriteRejected):
            self.ec.write_table("t", bytes(3))
        self.assertEqual(self.mem.writes, [])

    def test_only_a_writable_table(self):
        for name in ("ro", "b"):
            with self.subTest(name=name), self.assertRaises(ec_mod.ECWriteRejected):
                self.ec.write_table(name, bytes(4))
        with self.assertRaises(ec_mod.ECWriteRejected):
            self.ec.write("t", 1)                # a table is never one byte

    def test_a_mask_confirms_only_its_bits(self):
        """0x07C5 on the G2: written 0xC0, the EC sets bit 5 itself."""
        class Sets5(_Memory):
            def read(self, addr):
                return super().read(addr) | (0x20 if addr == 0x07C5 else 0)
        mem = Sets5(frozenset())
        e = ec_mod.EC({}, self.REGS, mem)
        with self.assertRaises(ec_mod.ECWriteRejected):
            e.write("b", 0xC0)
        e.write("b", 0xC0, mask=0xC0)
        self.assertEqual(e.read("b"), 0xE0)

    def test_a_byte_that_wont_stick_is_refused(self):
        class Stuck(_Memory):
            def write(self, addr, value):
                super().write(addr, 0 if addr == 0x0F02 else value)
        e = ec_mod.EC({}, self.REGS, Stuck(frozenset()))
        with self.assertRaises(ec_mod.ECWriteRejected) as cm:
            e.write_table("t", bytes([1, 2, 3, 4]))
        self.assertIn("0x0F02", str(cm.exception))
