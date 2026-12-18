# SPDX-License-Identifier: MIT
"""What the HYDROC-16 G2 gets written, recorded before the vendors/ migration.

docs/declarative-vendors.md moves identification, the EC transport, the
mode code and the GPU-mode code into vendors/ and config/. This file pins
what reaches the hardware while that happens: the exact EC writes and
firmware-variable writes for every G2 operation, and what each reading
decodes to. The migration is correct when these pass with the scenarios and
expectations below unchanged.

The machine is faked at the operating system (tests/machines/fake_machine.py), and
the engine is driven from the top. Everything between runs for real. The
calls into today's internal APIs are all in ADAPTER below: a later step may
rewrite those few lines to reach the same engine operation, and nothing
else.
"""

import unittest
from unittest import mock

from tests.machines.fake_machine import FakeMachine

# ---------------------------------------------------------------- ADAPTER --
# The only part of this file later steps may edit.

from hydroc.gpu import mode as gpumode
from hydroc.core import hardware, machine
from hydroc.performance import modes as nativemode


def fresh_identity():
    """Forget the pinned test machine: identify from the fake machine."""
    machine.pin(None)


def restore_identity():
    machine.pin(machine.UNIDENTIFIED)    # tests/__init__.py's default


def machine_name():
    return machine.current().name


def engine():
    return hardware.Hardware()


def apply(eng, desired):
    """-> [(key, ok)] for every change the engine reports."""
    return [(c.setting, c.ok) for c in eng.apply(desired)]


def mode_of(eng):
    return eng.read_state().get("native_mode")


def next_mode(current):
    """What the Performance button moves to from `current`."""
    return nativemode.next_in_cycle(machine.get(), current)


def set_gpu_mode(mode):
    return gpumode.set_mode(mode, confirm=True, acknowledge_risks=True)


def gpu_status():
    return gpumode.status()


GpuRefused = gpumode.GpuModeError
# ------------------------------------------------------------ END ADAPTER --

MODE = 0x0751
VALUE = {"beast": 0x30, "balanced": 0x20, "office": 0xA0}
OEM = "OemMagicVariable-9f33f85c-13ca-4fd1-9c4a-96217722c593"
DOOR = "OemMagicDoor-9f33f85c-13ca-4fd1-9c4a-96217722c593"


class Recorded(unittest.TestCase):

    def machine(self, **kw) -> FakeMachine:
        fresh_identity()
        m = FakeMachine(**kw).start()
        self.addCleanup(restore_identity)
        self.addCleanup(m.stop)
        return m


class Identity(Recorded):

    def test_the_fake_is_a_g2(self):
        self.machine()
        self.assertEqual(machine_name(), "HYDROC-16 G2")

    def test_the_model_block_lists_every_control_it_writes(self):
        """The UI's banner once said only the modes were written."""
        self.machine()
        self.assertEqual(machine.legacy_summary()["ec_writes"],
                         ["modes", "fan_boost", "fan_curve", "cpu_power", "gpu_power"])


class Modes(Recorded):

    def test_every_mode_change_is_one_write_of_0x0751(self):
        for start in VALUE:
            for target in VALUE:
                if start == target:
                    continue
                with self.subTest(start=start, target=target):
                    m = self.machine(regs={MODE: VALUE[start]})
                    eng = engine()
                    self.assertEqual(apply(eng, {"native_mode": target}),
                                     [("native_mode", True)])
                    self.assertEqual(m.ec_writes, [(MODE, VALUE[target])])
                    self.assertEqual(mode_of(eng), target)
                    m.stop()

    def test_the_current_mode_writes_nothing(self):
        m = self.machine(regs={MODE: 0xA0, 0x07E8: 0x88})
        self.assertEqual(apply(engine(), {"native_mode": "office"}), [])
        self.assertEqual(m.ec_writes, [])

    def test_what_each_value_reads_as(self):
        seen = {0x10: "beast", 0x30: "beast", 0x00: "balanced",
                0x20: "balanced", 0xA0: "office",
                0x80: None, 0x90: None,
                # Bit 6 is fan boost (measured 2026-12-16): the mode under it.
                0x70: "beast", 0x50: "beast", 0x60: "balanced",
                0x40: "balanced", 0xE0: "office"}
        for raw, mode in seen.items():
            with self.subTest(raw=hex(raw)):
                m = self.machine(regs={MODE: raw})
                self.assertEqual(mode_of(engine()), mode)
                self.assertEqual(m.ec_writes, [])
                m.stop()

    def test_firmware_that_does_not_follow_is_a_failure(self):
        m = self.machine(follows=False)
        self.assertEqual(apply(engine(), {"native_mode": "office"}),
                         [("native_mode", False)])
        self.assertEqual(m.ec_writes, [(MODE, 0xA0)])

    def test_fan_boost_goes_on_after_the_mode(self):
        # Bit 6, measured 2026-12-16: the mode's value first, then with it.
        m = self.machine()
        apply(engine(), {"native_mode": "office", "fan_boost": True})
        self.assertEqual(m.ec_writes, [(MODE, 0xA0), (MODE, 0xE0)])

    def test_unverified_controls_write_nothing(self):
        """Settings the G2 hasn't measured: the temperature limit (0x0786
        stays locked), and an old profile's G1 keys."""
        m = self.machine()
        apply(engine(), {"cpu_temp_limit_system": False, "cpu_temp_offset_c": 5,
                         "custom_profile": True, "cpu_pl1": 50,
                         "fan_mode": "manual"})
        self.assertEqual(m.ec_writes, [])

    def test_a_curve_the_tables_cant_take_writes_nothing(self):
        m = self.machine()
        got = apply(engine(), {"fan_curve_system": False,
                               "fan_curve_cpu": [[60, 50, 40]] * 16,
                               "fan_curve_gpu": [[60, 50, 40]] * 16})
        self.assertEqual(got, [("fan_curve_cpu", False)])
        self.assertEqual(m.ec_writes, [])

    def test_the_button_cycles_purple_blue_green(self):
        self.machine()
        self.assertEqual(next_mode("beast"), "balanced")
        self.assertEqual(next_mode("balanced"), "office")
        self.assertEqual(next_mode("office"), "beast")
        self.assertEqual(next_mode(None), "beast")


class Power(Recorded):
    """CPU and GPU power on a G2, measured 2026-12-16, through the engine."""

    MINE = {"cpu_power_system": False, "cpu_power_w": {"sustained": 100, "short": 120},
            "gpu_power_system": False, "gpu_ctgp_offset": 10}

    def test_taking_both(self):
        m = self.machine()
        self.assertEqual(apply(engine(), self.MINE),
                         [("cpu_power_w", True), ("gpu_ctgp_offset", True)])
        self.assertEqual(m.smu_sends, [("mp1", 0x5F, 100_000), ("mp1", 0x3E, 120_000)])
        self.assertEqual(m.ec_writes, [(0x0727, 0x40), (0x0743, 0x05), (0x0744, 10),
                                       (0x0745, 0), (0x0746, 0)])
        state = engine().read_state()
        self.assertEqual(state["gpu_ctgp_offset"], 10)
        self.assertNotIn("cpu_power_w", state)        # the SMU's don't read back

    def test_again_the_cpu_is_sent_and_the_gpu_is_not(self):
        m = self.machine()
        apply(engine(), self.MINE)
        m.ec_writes.clear(), m.smu_sends.clear()
        apply(engine(), self.MINE)
        self.assertEqual(len(m.smu_sends), 2)
        self.assertEqual(m.ec_writes, [])

    def test_the_systems_are_never_touched(self):
        m = self.machine()
        apply(engine(), {"cpu_power_system": True, "cpu_power_w": {"sustained": 100},
                         "gpu_power_system": True, "gpu_ctgp_offset": 10})
        self.assertEqual((m.ec_writes, m.smu_sends), ([], []))

    def test_handing_both_back(self):
        m = self.machine()
        apply(engine(), self.MINE)
        m.ec_writes.clear(), m.smu_sends.clear()
        back = {"cpu_power_system": True, "gpu_power_system": True}
        changes = [(c.setting, c.ok) for c in engine().apply(back, previous=self.MINE)]
        self.assertEqual(changes, [("cpu_power_system", True), ("gpu_power_system", True)])
        self.assertEqual(m.ec_writes, [(MODE, 0x20), (MODE, 0x30),        # Beast again
                                       (0x0744, 0), (0x0743, 0), (0x0727, 0x00)])
        self.assertEqual(m.smu_sends, [])


class GpuMode(Recorded):

    def test_what_each_byte_reads_as(self):
        for byte, (mode, label) in {0x00: ("dynamic", "Hybrid"),
                                    0x01: ("dgpu", "dGPU only"),
                                    0x02: ("igpu", "iGPU only")}.items():
            with self.subTest(byte=byte):
                m = self.machine(gpu_mode=byte)
                st = gpu_status()
                self.assertEqual((st["mode"], st["label"]), (mode, label))
                self.assertTrue(st["writable"])
                self.assertEqual((m.ec_writes, m.uefi_writes), ([], []))
                m.stop()

    def test_unknown_byte_reads_as_no_mode(self):
        m = self.machine(gpu_mode=0x04)        # the G1's Dynamic
        self.assertIsNone(gpu_status()["mode"])
        self.assertEqual(m.uefi_writes, [])

    def test_hybrid_to_dgpu_opens_the_door_then_writes_one_byte(self):
        m = self.machine(gpu_mode=0x00)
        before = m.var(OEM)
        set_gpu_mode("dgpu")
        self.assertEqual(m.uefi_writes, ["OemMagicDoor", "OemMagicVariable"])
        self.assertEqual(m.var(DOOR), (0x7, b"\x01"))
        attrs, data = m.var(OEM)
        want = bytearray(before[1])
        want[0x62] = 0x01
        self.assertEqual((attrs, data), (before[0], bytes(want)))
        self.assertEqual(m.ec_writes, [])

    def test_dgpu_back_to_hybrid(self):
        m = self.machine(gpu_mode=0x01)
        set_gpu_mode("dynamic")
        self.assertEqual(m.uefi_writes, ["OemMagicDoor", "OemMagicVariable"])
        self.assertEqual(m.var(OEM)[1][0x62], 0x00)

    def test_the_current_mode_writes_nothing(self):
        m = self.machine(gpu_mode=0x01)
        set_gpu_mode("dgpu")
        self.assertEqual(m.uefi_writes, [])

    def test_igpu_only_is_refused(self):
        """The G2's BIOS menu cannot set it, so it could not undo it."""
        m = self.machine(gpu_mode=0x00)
        with self.assertRaises(GpuRefused):
            set_gpu_mode("igpu")
        self.assertEqual(m.uefi_writes, [])
        self.assertEqual(m.var(OEM)[1][0x62], 0x00)

    def test_a_missing_door_is_never_created(self):
        import os
        m = self.machine(gpu_mode=0x00)
        os.remove(os.path.join(m.efivars, DOOR))
        with self.assertRaises(GpuRefused):
            set_gpu_mode("dgpu")
        self.assertEqual(m.uefi_writes, [])
        self.assertFalse(os.path.exists(os.path.join(m.efivars, DOOR)))


class Fans(Recorded):
    """The fan curves on a G2, measured 2026-12-16, through the engine."""

    CURVE = [[0, 0, 30], [40, 37, 35], [60, 57, 50], [80, 77, 80]]
    MINE = {"fan_curve_system": False, "fan_curve_cpu": CURVE, "fan_curve_gpu": CURVE}

    def setUp(self):
        import time
        p = mock.patch.object(time, "sleep")
        p.start()
        self.addCleanup(p.stop)

    def test_taking_them_and_giving_them_back(self):
        m = self.machine(regs={0x07C5: 0x60})
        self.assertEqual(apply(engine(), self.MINE),
                         [("fan_curve_cpu", True), ("fan_curve_gpu", True)])
        self.assertEqual(m.ec_writes[0], (0x0727, 0x40))
        self.assertEqual(m.ec_writes[-1], (0x07C6, 0x04))
        state = engine().read_state()
        self.assertEqual(state["fan_curve_cpu"], self.CURVE)
        self.assertEqual(state["fan_curve_gpu"], self.CURVE)

        m.ec_writes.clear()
        eng = engine()
        changes = eng.apply({"fan_curve_system": True}, previous=self.MINE)
        self.assertEqual([(c.setting, c.ok) for c in changes], [("fan_curve_system", True)])
        self.assertEqual(m.ec_writes[-1], (0x0727, 0x00))
        self.assertEqual(m.regs[0x07C5], 0x60)
        self.assertIsNone(engine().read_state().get("fan_curve_cpu"))

    def test_a_mode_change_keeps_them(self):
        """Measured 2026-12-17: each mode took with the tables in force,
        and the tables, the switch and the latch all stayed."""
        m = self.machine(regs={0x07C5: 0x60})
        apply(engine(), {"native_mode": "beast", **self.MINE})
        m.ec_writes.clear()
        # The curves go on again after a mode, as every group's values do:
        # no table byte (none changed), no latch (it's held), only the
        # switch and the re-read edge.
        self.assertEqual(apply(engine(), {"native_mode": "office", **self.MINE}),
                         [("native_mode", True), ("fan_curve_cpu", True),
                          ("fan_curve_gpu", True)])
        self.assertEqual(m.ec_writes, [(MODE, VALUE["office"]), (0x07C5, 0xC0),
                                       (0x07C6, 0x00), (0x07C6, 0x04)])
        state = engine().read_state()
        self.assertEqual(state["native_mode"], "office")
        self.assertEqual(state["fan_curve_cpu"], self.CURVE)


if __name__ == "__main__":
    unittest.main()
