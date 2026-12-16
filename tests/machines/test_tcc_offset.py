# SPDX-License-Identifier: MIT
"""The CPU temperature limit -- the TCC offset.

Control Center's SetCpuTccOffset(offset, enable) writes EC 0x0786 =
0x80|offset, or 0 when disabled, and nothing else (tools/diagnostics/hydroc16_g1/TCC-OFFSET-TESTS.md). The
offset the CPU actually runs is read back through the kernel's "TCC Offset"
cooling device. These pin the byte, the read-back, and how the profile keys
apply and drift.
"""

from tests import REPO_ROOT
import fcntl
import os
import tempfile
import threading
import unittest
from unittest import mock

from hydroc.cpu import tcc
from hydroc.core.ec import EC, REG_TCC_OFFSET, Transport
from vendors.chassis.uniwill import ec as transport_mod


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(text)


class KernelReadTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.thermal = os.path.join(self.tmp.name, "thermal")
        self.hwmon = os.path.join(self.tmp.name, "hwmon")

    def test_finds_the_tcc_device_among_others(self):
        _write(os.path.join(self.thermal, "cooling_device0", "type"), "Processor\n")
        _write(os.path.join(self.thermal, "cooling_device38", "type"), "TCC Offset\n")
        _write(os.path.join(self.thermal, "cooling_device38", "cur_state"), "5\n")
        _write(os.path.join(self.thermal, "cooling_device38", "max_state"), "63\n")
        self.assertEqual(tcc.applied(self.thermal), 5)
        self.assertEqual(tcc.maximum(self.thermal), 63)

    def test_no_device_is_none_not_an_error(self):
        os.makedirs(self.thermal)
        self.assertIsNone(tcc.device(self.thermal))
        self.assertIsNone(tcc.applied(self.thermal))

    def test_tjmax_from_coretemp(self):
        _write(os.path.join(self.hwmon, "hwmon1", "name"), "acpitz\n")
        _write(os.path.join(self.hwmon, "hwmon5", "name"), "coretemp\n")
        _write(os.path.join(self.hwmon, "hwmon5", "temp1_crit"), "100000\n")
        self.assertEqual(tcc.tjmax(self.hwmon), 100)


class EcByteTest(unittest.TestCase):
    """Byte for byte what Control Center writes."""

    def ec(self, raw=0):
        e = EC.__new__(EC)
        e.read = mock.Mock(return_value=raw)
        e.write_verify = mock.Mock()
        return e

    def test_enabled_is_0x80_or_offset(self):
        e = self.ec()
        e.set_tcc_offset(True, 10)
        e.write_verify.assert_called_once_with(REG_TCC_OFFSET, 0x8A)

    def test_disabled_writes_zero_whatever_the_offset(self):
        e = self.ec()
        e.set_tcc_offset(False, 20)
        e.write_verify.assert_called_once_with(REG_TCC_OFFSET, 0)

    def test_out_of_range_is_refused_before_any_write(self):
        e = self.ec()
        with self.assertRaises(ValueError):
            e.set_tcc_offset(True, 64)
        e.write_verify.assert_not_called()

    def test_read_decodes_enable_and_offset(self):
        self.assertEqual(self.ec(0x8A).get_tcc_offset(),
                         {"enabled": True, "offset": 10, "raw": 0x8A})

    def test_a_disabled_byte_reports_no_offset(self):
        # The low bits mean nothing without bit 7; reporting them would be a
        # phantom offset in the UI and phantom drift in the banner.
        self.assertEqual(self.ec(0x0A).get_tcc_offset()["offset"], 0)


class CardTest(unittest.TestCase):
    """The card speaks in degrees; the profile and EC keep the offset."""

    def setUp(self):
        root = REPO_ROOT
        with open(os.path.join(root, "ui", "web", "index.html"), encoding="utf8") as fh:
            self.src = fh.read()

    def _bind(self):
        i = self.src.index("if(tccr){")
        return self.src[i:self.src.index("$('#tccset').onclick=set;", i)]

    def test_the_limit_is_typed_as_a_temperature_with_no_spinner(self):
        # A number input's arrows fought the user mid-entry; text has none.
        self.assertIn('type="text" class="tempin" id="tcc" data-keep', self.src)
        self.assertNotIn('type="number" class="tempin"', self.src)
        self.assertNotIn('type="range" id="tcc"', self.src)

    def test_only_set_or_enter_writes(self):
        b = self._bind()
        self.assertIn('id="tccset"', self.src)
        self.assertIn("e.key==='Enter'", b)
        for auto in ("tccr.onblur", "tccr.onchange", "setTimeout"):
            self.assertNotIn(auto, b, f"{auto} would write without Set")
        # Typing only records the draft.
        oninput = b[b.index("tccr.oninput"):b.index("const set=")]
        self.assertNotIn("applySettings", oninput)

    def test_the_temperature_is_converted_to_the_offset(self):
        # 95 on a 100 degree part is an offset of 5.
        self.assertIn("cpu_tcc_offset:tj-t", self._bind())

    def test_only_whole_degrees_inside_the_range_are_sent(self):
        self.assertIn(r"!/^\d+$/.test(raw)||t<lo||t>tj", self._bind())

    def test_a_refresh_keeps_what_is_being_typed(self):
        # The draft lives in S, and render() restores focus to data-keep.
        self.assertIn("value=\"${esc(draft??cur)}\"", self.src)
        self.assertIn("ae.hasAttribute('data-keep')", self.src)


class CrossProcessLockTest(unittest.TestCase):
    """The daemon and a probe share /proc/acpi/call; neither may read the
    other's answer."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.lock = os.path.join(self.tmp.name, "run", "ec.lock")
        self.call = os.path.join(self.tmp.name, "call")
        open(self.call, "w").close()
        p = mock.patch.object(transport_mod, "LOCK_PATH", self.lock)
        p.start()
        self.addCleanup(p.stop)
        old = Transport._lockfd
        Transport._lockfd = None
        self.addCleanup(self._restore, old)

    def _restore(self, old):
        if Transport._lockfd not in (None, -1):
            os.close(Transport._lockfd)
        Transport._lockfd = old

    def test_a_call_waits_for_another_holder(self):
        Transport._process_lock()                       # create the lock file
        other = os.open(self.lock, os.O_RDWR)    # another process's handle
        self.addCleanup(os.close, other)
        fcntl.flock(other, fcntl.LOCK_EX)
        done = threading.Event()

        def call():
            EC(self.call)._call("\\_SB.INOU.ECRR 0x786")
            done.set()

        t = threading.Thread(target=call, daemon=True)
        t.start()
        self.assertFalse(done.wait(0.2), "the call did not wait for the lock")
        fcntl.flock(other, fcntl.LOCK_UN)
        self.assertTrue(done.wait(2), "the call never got the lock")

    def test_without_a_lock_file_it_still_works(self):
        with mock.patch.object(transport_mod, "LOCK_PATH", "/proc/no-such/ec.lock"):
            Transport._lockfd = None
            self.assertIsNone(Transport._process_lock())
            EC(self.call)._call("\\_SB.INOU.ECRR 0x786")


if __name__ == "__main__":
    unittest.main()
