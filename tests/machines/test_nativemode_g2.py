# SPDX-License-Identifier: MIT
"""The G2's own performance modes: one register, and the firmware does the rest.

Measured on a HYDROC-16 G2 on 2026-12-15:

  * the firmware's own button cycle writes 0x0751 = 0x00/0x20 (Blue),
    0xA0 (Green), 0x10/0x30 (Purple), and with it fills in five registers
    -- 0x07E8 among them, whose bits 7 and 4 track 0x0751's -- and nothing
    the G1 sequence or UCU writes besides;
  * with the driver loaded, ONE write of 0x20, 0xA0 or 0x30 does exactly
    what a button press does: LED, the five registers, fans running
    throughout, and writing the old value back restores it;
  * the three modes hold 45 / 85 / 145 W sustained under the same
    all-core load.

So a G2 mode is one write, verified by the firmware's own mode record.
None of the G1 sequence -- fan tables, latch, power limits -- belongs on it,
and bit 7 is not the G1's fan-stopping bit here (the firmware sets it for
Office itself, and the fans ran through a 20 s hold).
"""

import unittest
from unittest import mock

from hydroc import hardware, model
from hydroc import nativemode as nm
from hydroc.hardware import Hardware


class FirmwareEC:
    """A G2 EC: writing 0x0751 makes the firmware update its mode record,
    unless told not to follow."""

    def __init__(self, mode_reg=0x30, follows=True):
        self.regs = {0x0751: mode_reg, 0x07E8: mode_reg & 0x90 | 0x08,
                     0x0727: 0x40}
        self.follows = follows
        self.log = []

    def read(self, addr):
        return self.regs.get(addr, 0)

    def write_verify(self, addr, value):
        self.log.append((addr, value))
        self.regs[addr] = value
        if addr == 0x0751 and self.follows:
            self.regs[0x07E8] = (value & 0x90) | 0x08

    def __getattr__(self, name):
        # Anything from the G1 sequence (set_power_limit, set_custom_profile,
        # custom_profile_enabled ...) is a bug on a G2.
        raise AssertionError(f"G2 path called ec.{name}")


class G2Case(unittest.TestCase):
    def setUp(self):
        model.pin(model.G2)
        self.addCleanup(model.pin, model.G1)


class ModelTest(G2Case):

    def test_the_mode_register_is_the_only_one_unlocked(self):
        self.assertEqual(model.G2.ec_writable, frozenset({0x0751}))
        self.assertTrue(model.G2.allows("native_mode"))

    def test_fan_boost_is_not_unlocked_with_it(self):
        """Bit 6 of the same register, never measured on a G2."""
        self.assertFalse(model.G2.allows("fan_boost"))
        self.assertIn("fan_boost", hardware.unsupported_keys(model.G2))
        self.assertNotIn("native_mode", hardware.unsupported_keys(model.G2))

    def test_the_g1_keeps_fan_boost(self):
        self.assertTrue(model.G1.allows("fan_boost"))


class DecodeTest(G2Case):

    def test_every_value_the_firmware_was_seen_to_use(self):
        for raw, name in ((0x00, "balanced"), (0x20, "balanced"),
                          (0x10, "beast"), (0x30, "beast"),
                          (0xA0, "office")):
            self.assertEqual(nm.decode(raw), name, hex(raw))

    def test_values_never_seen_are_not_guessed(self):
        for raw in (0x80, 0x90, 0x50, 0x70, 0xE0, 0x01):
            self.assertIsNone(nm.decode(raw), hex(raw))

    def test_the_g1_decoding_is_unchanged(self):
        model.pin(model.G1)
        self.assertIsNone(nm.decode(0x20))
        self.assertEqual(nm.decode(0x10 | 0x40), "beast")

    def test_current_ignores_the_g1_latch(self):
        """0x0727 reads 0x40 or 0x00 from one G2 boot to the next with
        nothing writing it; it is not known to mean Custom here."""
        st = nm.current(FirmwareEC(0x20))
        self.assertEqual(st["mode"], "balanced")
        self.assertFalse(st["custom_latched"])
        self.assertFalse(st["boost"])


class ApplyTest(G2Case):

    def test_each_mode_is_one_write_of_the_measured_value(self):
        for mode, value in (("beast", 0x30), ("balanced", 0x20),
                            ("office", 0xA0)):
            ec = FirmwareEC(0x10 if mode != "beast" else 0x20)
            nm.apply(ec, mode)
            self.assertEqual(ec.log, [(0x0751, value)], mode)

    def test_office_needs_no_fan_table_on_a_g2(self):
        ec = FirmwareEC()
        with mock.patch.object(nm.fancurve, "apply_curves") as ac, \
             mock.patch.object(nm, "tables_populated") as tp:
            nm.apply(ec, "office")
        ac.assert_not_called()
        tp.assert_not_called()
        self.assertEqual(ec.regs[0x0751], 0xA0)

    def test_a_write_the_firmware_does_not_follow_is_an_error(self):
        ec = FirmwareEC(0x30, follows=False)
        with mock.patch.object(nm, "G2_FOLLOW_S", 0.05):
            with self.assertRaises(nm.NativeModeError) as cm:
                nm.apply(ec, "balanced")
        self.assertIn("0x07E8", str(cm.exception))

    def test_boost_is_refused_before_anything_is_written(self):
        ec = FirmwareEC()
        with self.assertRaises(nm.NativeModeError):
            nm.apply(ec, "beast", boost=True)
        self.assertEqual(ec.log, [])

    def test_an_unknown_mode_is_refused(self):
        ec = FirmwareEC()
        with self.assertRaises(nm.NativeModeError):
            nm.apply(ec, "turbo")
        self.assertEqual(ec.log, [])


class CycleTest(G2Case):

    def test_the_cycle_is_the_firmware_order(self):
        """Purple -> Blue -> Green -> Purple, as the button does it with
        the driver unloaded."""
        self.assertEqual(nm.next_in_cycle("beast"), "balanced")
        self.assertEqual(nm.next_in_cycle("balanced"), "office")
        self.assertEqual(nm.next_in_cycle("office"), "beast")

    def test_the_g1_cycle_is_unchanged(self):
        model.pin(model.G1)
        self.assertEqual(nm.next_in_cycle("office"), "balanced")

    def test_describe_lists_the_g2_modes_in_its_order(self):
        d = nm.describe()
        self.assertEqual([m["id"] for m in d], ["beast", "balanced", "office"])
        self.assertEqual([m["value"] for m in d], [0x30, 0x20, 0xA0])
        for m in d:
            self.assertIn(" W", m["desc"], "the measured limit is the point")


class HardwareTest(G2Case):

    def test_state_reports_the_mode_and_not_boost_or_latch(self):
        hw = Hardware.__new__(Hardware)
        hw.ec = mock.MagicMock()
        hw.ec.read.side_effect = lambda a: {0x0751: 0x20}.get(a, 0)
        hw.ec.get_power_limits.return_value = {
            k: 0 for k in ("pl1_setting", "pl2_setting", "pl4_setting",
                           "double_pl4", "pl1_live", "pl2_live", "pl4_live")}
        with mock.patch.object(hardware.EC, "available",
                               return_value=(True, "")), \
             mock.patch.object(hardware.gpumode, "status", return_value={}), \
             mock.patch.object(hardware.fancurve, "is_enabled",
                               return_value=False), \
             mock.patch.object(hardware.fancurve, "is_split",
                               return_value=True):
            state = Hardware.read_state(hw)
        self.assertEqual(state["native_mode"], "balanced")
        self.assertNotIn("fan_boost", state)
        self.assertNotIn("custom_profile", state)
        hw.ec.custom_profile_enabled.assert_not_called()

    def test_apply_writes_the_mode_and_drops_boost(self):
        from tests.machines.test_model_gating import _Stub
        stub = _Stub({"native_mode": "beast", "fan_mode": "auto"})
        with mock.patch.object(hardware.nativemode, "apply") as ap, \
             mock.patch.object(hardware.nativemode, "set_boost") as sb:
            changes = Hardware.apply(stub, {"native_mode": "office",
                                            "fan_boost": True,
                                            "cpu_pl1": 75})
        ap.assert_called_once_with(stub.ec, "office", boost=False)
        sb.assert_not_called()
        self.assertEqual([c.setting for c in changes], ["native_mode"])
        stub.ec.set_power_limit.assert_not_called()


class ButtonTest(G2Case):

    def test_the_button_cycles_modes_even_if_set_to_presets(self):
        """Presets are Custom, which the G2 cannot write: a press must not
        silently do nothing."""
        from hydroc import server
        with mock.patch.object(server, "_hw") as hw, \
             mock.patch.object(server, "load_profile",
                               return_value=({"button_cycle": "presets"}, None)), \
             mock.patch.object(server, "apply_native") as an, \
             mock.patch.object(server, "apply_preset") as ap:
            hw.read_state.return_value = {"native_mode": "beast"}
            server._on_profile_button()
        an.assert_called_once_with("balanced")
        ap.assert_not_called()


if __name__ == "__main__":
    unittest.main()
