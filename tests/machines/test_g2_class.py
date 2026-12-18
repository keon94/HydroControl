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
LATCH, CONTROL, CTGP, TPP, DB, CTGP_MAX = 0x0727, 0x0743, 0x0744, 0x0745, 0x0746, 0x0788
GPU_REGS = (LATCH, CONTROL, CTGP, TPP, DB)
# The fan tables and their two switches, measured 2026-12-16 with the latch.
FAN_REGS = (0x07C5, 0x07C6, *range(0x0F00, 0x0F60))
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
        for cap in ("modes", "gpu_mode", "fan_boost", "gpu_power", "cpu_power",
                    "fan_curve"):
            self.assertEqual(g.source(cap), "config", cap)
        # 0x0786 stays locked on the G2: no temperature limit.
        self.assertFalse(g.supports("cpu_temp_limit"))

    def test_the_modes_in_button_order(self):
        modes = self.g2().modes()
        self.assertEqual([(m.id, m.label) for m in modes],
                         [("beast", "Beast"), ("balanced", "Balanced"), ("office", "Office")])
        self.assertIn("145 W", modes[0].description)

    def test_off_the_brick_only_office_is_taken(self):
        # Measured 2026-12-17 on battery; USB-C that powers it, not yet.
        self.assertEqual({m.id: m.refused_on for m in self.g2().modes()},
                         {"beast": ("battery",), "balanced": ("battery",), "office": ()})

    def test_what_each_value_reads_as(self):
        seen = {0x10: "beast", 0x30: "beast", 0x00: "balanced",
                0x20: "balanced", 0xA0: "office",
                0x80: None, 0x90: None,
                # Bit 6 is fan boost (measured 2026-12-16): the mode under it.
                0x70: "beast", 0x50: "beast", 0x60: "balanced",
                0x40: "balanced", 0xE0: "office"}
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

    def test_only_the_measured_registers_can_be_written(self):
        g = self.g2()
        self.assertEqual(g.ec.transport.writable, frozenset({MODE, *GPU_REGS, *FAN_REGS}))
        for name in ("mode_record", "ap_oem", "gpu_ctgp_max", "fan_cpu_pwm", "fan_gpu_pwm"):
            with self.assertRaises(ECWriteRejected):
                g.ec.write(name, 0)
        for addr in (0x0741, 0x0786, 0x0783, 0x0788, 0x075B, 0x075C, 0x0F60):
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


class FanBoost(G2Test):

    def test_reads_bit_6(self):
        self.assertFalse(self.g2().fan_boost())
        self.m.stop()
        self.assertTrue(self.g2(regs={MODE: 0x70}).fan_boost())

    def test_on_sets_bit_6_alone_and_keeps_the_mode(self):
        for mode, value in VALUE.items():
            with self.subTest(mode=mode):
                g = self.g2(regs={MODE: value})
                g.set_fan_boost(True)
                self.assertEqual(self.m.ec_writes, [(MODE, value | 0x40)])
                self.assertEqual(g.current_mode(), mode)
                self.assertTrue(g.fan_boost())
                g.set_fan_boost(False)
                self.assertEqual(self.m.ec_writes[-1], (MODE, value))
                self.m.stop()

    def test_no_write_when_it_already_is(self):
        # A write of 0x0751 is a press of the button, so none without need.
        g = self.g2(regs={MODE: 0x70})
        g.set_fan_boost(True)
        self.assertEqual(self.m.ec_writes, [])

    def test_a_mode_change_clears_it(self):
        g = self.g2(regs={MODE: 0x70})
        g.apply_mode("balanced")
        self.assertEqual(self.m.ec_writes, [(MODE, 0x20)])
        self.assertFalse(g.fan_boost())


class GpuPower(G2Test):

    def test_the_range(self):
        p = self.g2(regs={CTGP_MAX: 55}).gpu_power()
        self.assertEqual((p.min_w, p.max_w, p.base_w), (0, 55, 95))
        self.assertIn("175 W", p.note)

    def test_the_firmwares_max_only_lowers_it(self):
        self.assertEqual(self.g2(regs={CTGP_MAX: 30}).gpu_power().max_w, 30)
        self.m.stop()
        self.assertEqual(self.g2(regs={CTGP_MAX: 200}).gpu_power().max_w, 55)
        self.m.stop()
        self.assertEqual(self.g2(regs={CTGP_MAX: 0}).gpu_power().max_w, 55)

    def test_the_firmwares_until_taken(self):
        self.assertIsNone(self.g2().current_gpu_power())
        self.m.stop()
        # The latch alone, as some boots leave it, isn't taking it.
        self.assertIsNone(self.g2(regs={LATCH: 0x40, CTGP: 9}).current_gpu_power())
        self.m.stop()
        # Nor are the registers without the latch: the EC ignored them.
        self.assertIsNone(self.g2(regs={CONTROL: 5, CTGP: 9}).current_gpu_power())

    def test_set_writes_the_measured_sequence(self):
        g = self.g2(regs={LATCH: 0x02})
        g.set_gpu_power(10)
        self.assertEqual(self.m.ec_writes, [(LATCH, 0x42), (CONTROL, 0x05), (CTGP, 10),
                                            (TPP, 0), (DB, 0)])
        self.assertEqual(g.current_gpu_power(), 10)

    def test_a_set_latch_is_not_written_again(self):
        g = self.g2(regs={LATCH: 0x40})
        g.set_gpu_power(20)
        self.assertEqual([a for a, _ in self.m.ec_writes], [CONTROL, CTGP, TPP, DB])

    def test_out_of_range_writes_nothing(self):
        g = self.g2(regs={CTGP_MAX: 55})
        for bad in (-1, 56, 300, "10", 10.0):
            with self.subTest(bad=bad), self.assertRaises(MachineError):
                g.set_gpu_power(bad)
        self.assertEqual(self.m.ec_writes, [])

    def test_refused_without_the_drivers_manual_control(self):
        g = self.g2(regs={0x0741: 0x00})
        with self.assertRaises(MachineError) as cm:
            g.set_gpu_power(10)
        self.assertIn("manual control", str(cm.exception))
        self.assertEqual(self.m.ec_writes, [])

    def test_release_zeroes_them_latch_last_and_keeps_its_other_bits(self):
        g = self.g2(regs={LATCH: 0x42})
        g.set_gpu_power(10)
        self.m.ec_writes.clear()
        g.release_gpu_power()
        self.assertEqual(self.m.ec_writes, [(CTGP, 0), (CONTROL, 0), (LATCH, 0x02)])
        self.assertIsNone(g.current_gpu_power())

    def test_release_of_nothing_writes_nothing(self):
        g = self.g2()
        g.release_gpu_power()
        self.assertEqual(self.m.ec_writes, [])

    def test_a_mode_that_wont_follow_names_the_register(self):
        g = self.g2(follows=False)
        g.FOLLOW_S = 0.2
        with self.assertRaises(MachineError) as cm:
            g.apply_mode("office")
        self.assertIn("0x07E8", str(cm.exception))


class CpuPower(G2Test):

    def test_the_limits(self):
        p = self.g2().cpu_power()
        self.assertFalse(p.readable)
        self.assertEqual([(lim.id, lim.min_w, lim.max_w) for lim in p.limits],
                         [("sustained", 25, 145), ("short", 25, 145)])
        self.assertNotIn("Can't be set", p.note)

    def test_never_read_back(self):
        self.assertIsNone(self.g2().current_cpu_power())
        self.assertEqual(self.m.smu_sends, [])

    def test_set_sends_milliwatts_in_order(self):
        g = self.g2()
        g.set_cpu_power({"short": 120, "sustained": 100})
        self.assertEqual(self.m.smu_sends, [("mp1", 0x5F, 100_000), ("mp1", 0x3E, 120_000)])
        self.assertEqual(self.m.ec_writes, [])

    def test_one_limit_alone(self):
        g = self.g2()
        g.set_cpu_power({"sustained": 80})
        self.assertEqual(self.m.smu_sends, [("mp1", 0x5F, 80_000)])

    def test_bad_values_send_nothing(self):
        g = self.g2()
        for bad in ({"sustained": 146}, {"sustained": 24}, {"short": "90"},
                    {"pl4": 90}, {"sustained": 100, "short": 90}):
            with self.subTest(bad=bad), self.assertRaises(MachineError):
                g.set_cpu_power(bad)
        self.assertEqual(self.m.smu_sends, [])

    def test_without_ryzen_smu(self):
        g = self.g2(smu=False)
        self.assertIn("ryzen_smu", g.cpu_power().note)
        with self.assertRaises(MachineError) as cm:
            g.set_cpu_power({"sustained": 100})
        self.assertIn("nothing was sent", str(cm.exception))
        self.assertEqual(self.m.smu_sends, [])

    def test_another_cpu_family_is_never_sent_to(self):
        g = self.g2(smu_codename=19)
        with self.assertRaises(MachineError) as cm:
            g.set_cpu_power({"sustained": 100})
        self.assertIn("19", str(cm.exception))
        self.assertEqual(self.m.smu_sends, [])

    def test_a_refusal_says_what_was_already_set(self):
        g = self.g2()
        self.m.smu_replies[("mp1", 0x3E)] = 0xFA
        with self.assertRaises(MachineError) as cm:
            g.set_cpu_power({"sustained": 100, "short": 120})
        self.assertIn("Sustained already set", str(cm.exception))

    def test_release_selects_the_mode_again_through_the_next(self):
        g = self.g2()
        g.release_cpu_power()
        self.assertEqual(self.m.ec_writes, [(MODE, 0x20), (MODE, 0x30)])
        self.assertEqual(g.current_mode(), "beast")
        self.assertEqual(self.m.smu_sends, [])

    def test_release_puts_fan_boost_back(self):
        g = self.g2(regs={MODE: 0xE0, 0x07E8: 0x88})
        g.release_cpu_power()
        self.assertEqual(self.m.ec_writes, [(MODE, 0x30), (MODE, 0xA0), (MODE, 0xE0)])
        self.assertEqual((g.current_mode(), g.fan_boost()), ("office", True))

    def test_release_with_an_unknown_mode_writes_nothing(self):
        g = self.g2(regs={MODE: 0x80})
        with self.assertRaises(MachineError):
            g.release_cpu_power()
        self.assertEqual(self.m.ec_writes, [])
