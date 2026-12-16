# SPDX-License-Identifier: MIT
"""vendors/brands/eluktronics/hydroc16/g2.py, built by detect() from the real
config/ and driven against the fake G2 (tests/machines/fake_machine.py).

What reaches the hardware matches tests/machines/test_g2_recorded.py, which
pins today's engine: one write of 0x0751 per mode, and the door then the
variable for the GPU mode.
"""

import os
import unittest

from tests.machines.fake_machine import OEM_GUID, FakeMachine
from vendors import loader
from vendors.chassis.uniwill.ec import ECWriteRejected
from vendors.protocols import MachineError

MODE = 0x0751
VALUE = {"beast": 0x30, "balanced": 0x20, "office": 0xA0}
OEM = f"OemMagicVariable-{OEM_GUID}"
DOOR = f"OemMagicDoor-{OEM_GUID}"


class G2Test(unittest.TestCase):

    def g2(self, **kw):
        self.m = FakeMachine(**kw).start()
        self.addCleanup(self.m.stop)
        d = loader.detect()
        self.assertIsNotNone(d.machine, d.why + (d.error or ""))
        return d.machine


class Modes(G2Test):

    def test_capabilities(self):
        g = self.g2()
        self.assertTrue(g.supports("modes") and g.supports("gpu_mode"))
        self.assertFalse(g.supports("power_limits"))

    def test_the_modes_in_button_order(self):
        modes = self.g2().modes()
        self.assertEqual([(m.id, m.label) for m in modes],
                         [("beast", "Beast"), ("balanced", "Balanced"), ("office", "Office")])
        self.assertIn("145 W", modes[0].description)

    def test_what_each_value_reads_as(self):
        seen = {0x10: "beast", 0x30: "beast", 0x00: "balanced",
                0x20: "balanced", 0xA0: "office",
                0x40: None, 0x80: None, 0x70: None, 0xE0: None}
        for raw, mode in seen.items():
            with self.subTest(raw=hex(raw)):
                self.assertEqual(self.g2(regs={MODE: raw}).current_mode(), mode)
                self.assertEqual(self.m.ec_writes, [])
                self.m.stop()

    def test_every_mode_change_is_one_write_of_0x0751(self):
        for start in VALUE:
            for target in VALUE:
                if start == target:
                    continue
                with self.subTest(start=start, target=target):
                    g = self.g2(regs={MODE: VALUE[start]})
                    g.apply_mode(target)
                    self.assertEqual(self.m.ec_writes, [(MODE, VALUE[target])])
                    self.assertEqual(g.current_mode(), target)
                    self.m.stop()

    def test_firmware_that_does_not_follow_is_a_failure(self):
        g = self.g2(follows=False)
        g.FOLLOW_S = 0.2
        with self.assertRaises(MachineError) as cm:
            g.apply_mode("office")
        self.assertIn("did not take it", str(cm.exception))
        self.assertEqual(self.m.ec_writes, [(MODE, 0xA0)])

    def test_an_unknown_mode_writes_nothing(self):
        g = self.g2()
        with self.assertRaises(MachineError):
            g.apply_mode("turbo")
        self.assertEqual(self.m.ec_writes, [])

    def test_only_0x0751_can_be_written(self):
        g = self.g2()
        self.assertEqual(g.ec.transport.writable, frozenset({MODE}))
        for name in ("mode_record", "ap_oem"):
            with self.assertRaises(ECWriteRejected):
                g.ec.write(name, 0)
        for addr in (0x0727, 0x0741, 0x0786, 0x0783):
            with self.assertRaises(ECWriteRejected):
                g.ec.transport.write(addr, 0)
        self.assertEqual(self.m.ec_writes, [])


class GpuMode(G2Test):

    def test_the_modes(self):
        info = self.g2().gpu_modes()
        self.assertEqual([(m.id, m.label, m.writable, m.panel) for m in info.modes],
                         [("dynamic", "Hybrid", True, "amd"),
                          ("dgpu", "dGPU only", True, "nvidia"),
                          ("igpu", "iGPU only", False, "amd")])
        self.assertEqual(info.igpu_vendor, "amd")
        self.assertIn("BIOS setup", info.recovery)

    def test_what_each_byte_reads_as(self):
        for byte, mode in {0x00: "dynamic", 0x01: "dgpu", 0x02: "igpu", 0x04: None}.items():
            with self.subTest(byte=byte):
                self.assertEqual(self.g2(gpu_mode=byte).current_gpu_mode(), mode)
                self.assertEqual(self.m.uefi_writes, [])
                self.m.stop()

    def test_hybrid_to_dgpu_opens_the_door_then_writes_one_byte(self):
        g = self.g2(gpu_mode=0x00)
        before = self.m.var(OEM)
        self.assertTrue(g.set_gpu_mode("dgpu"))
        self.assertEqual(self.m.uefi_writes, ["OemMagicDoor", "OemMagicVariable"])
        self.assertEqual(self.m.var(DOOR), (0x7, b"\x01"))
        want = bytearray(before[1])
        want[0x62] = 0x01
        self.assertEqual(self.m.var(OEM), (before[0], bytes(want)))
        self.assertEqual(self.m.ec_writes, [])

    def test_the_current_mode_writes_nothing(self):
        g = self.g2(gpu_mode=0x01)
        self.assertFalse(g.set_gpu_mode("dgpu"))
        self.assertEqual(self.m.uefi_writes, [])

    def test_igpu_only_is_refused(self):
        g = self.g2(gpu_mode=0x00)
        with self.assertRaises(MachineError) as cm:
            g.set_gpu_mode("igpu")
        self.assertIn("BIOS could not undo it", str(cm.exception))
        self.assertEqual(self.m.uefi_writes, [])

    def test_a_missing_door_is_never_created(self):
        g = self.g2()
        os.remove(os.path.join(self.m.efivars, DOOR))
        with self.assertRaises(MachineError):
            g.set_gpu_mode("dgpu")
        self.assertEqual(self.m.uefi_writes, [])
        self.assertFalse(os.path.exists(os.path.join(self.m.efivars, DOOR)))

    def test_an_unknown_stored_byte_is_never_overwritten(self):
        g = self.g2(gpu_mode=0x04)
        with self.assertRaises(MachineError) as cm:
            g.set_gpu_mode("dgpu")
        self.assertIn("0x04 is not a known mode", str(cm.exception))
        self.assertEqual(self.m.uefi_writes, [])

    def test_a_variable_of_another_size_is_not_touched(self):
        g = self.g2()
        self.m.put_var(OEM, bytes(179))
        with self.assertRaises(MachineError) as cm:
            g.current_gpu_mode()
        self.assertIn("expected 180 data bytes, got 179", str(cm.exception))
        with self.assertRaises(MachineError):
            g.set_gpu_mode("dgpu")
        self.assertEqual(self.m.uefi_writes, [])

    def test_an_unknown_mode(self):
        g = self.g2()
        with self.assertRaises(MachineError):
            g.set_gpu_mode("turbo")
        self.assertEqual(self.m.uefi_writes, [])


if __name__ == "__main__":
    unittest.main()
