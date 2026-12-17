# SPDX-License-Identifier: MIT
"""LPP dock frames, built by the adapter from config/'s `dock:`.

The pump codes are NOT in speed order -- 0 is High, 1 Max, 2 Low, 3 Medium --
and the dock accepts any byte without complaint, so treating the code as an
ordered scale silently puts it in the wrong mode. Nothing should pass a raw
integer; the adapter maps names to codes. These tests pin that mapping, in
config/ and through the adapter, so a future tidy-up into 0,1,2,3 fails
loudly instead of quietly mis-driving a pump.

Pure protocol construction -- no BLE, no transport.
"""

import unittest

from tests.machines import peripherals
from vendors.brands.eluktronics import lpp
from vendors.models import DockLight
from vendors.protocols import DockAdapter


def dock():
    return peripherals.of().dock


class ConfigTest(unittest.TestCase):

    def test_the_g2_has_the_lpp(self):
        d = dock()
        self.assertIsInstance(d, lpp.Lpp)
        self.assertIsInstance(d, DockAdapter)
        self.assertEqual(d.name, "CoolingSystem")

    def test_it_cools_with_water(self):
        d = dock()
        self.assertEqual(d.cooling.id, "water")
        self.assertEqual(d.cooling.name, "💧 Water")

    def test_no_pump_voltage_is_known_yet(self):
        # None measured or documented: none given, none shown.
        self.assertEqual(dock().pump_volts, {})

    def test_it_knows_itself_by_name(self):
        d = dock()
        self.assertTrue(d.is_dock("CoolingSystem LCT22002"))
        self.assertFalse(d.is_dock("Creative Stage Air"))
        self.assertFalse(d.is_dock(""))

    def test_the_link_is_the_nordic_uart_service(self):
        d = dock()
        self.assertEqual(d.tx_uuid, "6e400002-b5a3-f393-e0a9-e50e24dcca9e")
        self.assertEqual(d.rx_uuid, "6e400003-b5a3-f393-e0a9-e50e24dcca9e")

    def test_a_table_without_medium_is_a_problem(self):
        data = {"pump_modes": [{"name": "low", "code": 2}]}
        self.assertTrue(lpp.problems(data, "x"))

    def test_off_is_the_pump_frame_with_on_cleared(self):
        """Measured 2026-12-16: FE 1C 00 3C 03 stopped the pump; 01 is on."""
        d = dock()
        self.assertEqual(d.pump_off, "off")
        self.assertEqual(d.pump_frame("off"), bytes.fromhex("fe1c003c030000ef"))
        self.assertEqual(d.pump_frame("medium"), bytes.fromhex("fe1c013c030000ef"))
        self.assertEqual(d.describe(d.pump_frame("off")), "pump off")

    def test_only_the_lowest_mode_may_stop_the_pump(self):
        ok = {"pump_modes": [{"name": "off", "code": 9, "stops": True},
                             {"name": "medium", "code": 3}]}
        self.assertEqual(lpp.problems(ok, "x"), [])
        bad = {"pump_modes": [{"name": "medium", "code": 3},
                              {"name": "off", "code": 9, "stops": True}]}
        self.assertTrue(lpp.problems(bad, "x"))

    def test_a_repeated_code_is_a_problem(self):
        data = {"pump_modes": [{"name": "medium", "code": 3},
                               {"name": "high", "code": 3}]}
        self.assertTrue(lpp.problems(data, "x"))


class FrameShapeTest(unittest.TestCase):

    def test_frames_are_eight_bytes_delimited_by_FE_EF(self):
        d = dock()
        for frame in (d.fan_frame(50), d.pump_frame("low"),
                      d.status_frame(), *d.init_frames()):
            self.assertEqual(len(frame), 8, d.describe(frame))
            self.assertEqual(frame[0], 0xFE)
            self.assertEqual(frame[-1], 0xEF)

    def test_payload_is_zero_padded(self):
        self.assertEqual(dock().status_frame(),
                         bytes([0xFE, 0x32, 0, 0, 0, 0, 0, 0xEF]))


class PumpModeTest(unittest.TestCase):
    """The trap: these codes are not an ordered scale."""

    def codes(self):
        d = dock()
        return {m: d.pump_frame(m)[4] for m in d.pump_modes if m != d.pump_off}

    def test_pump_codes_are_not_in_speed_order(self):
        self.assertEqual(self.codes(), {"low": 2, "medium": 3, "high": 0, "max": 1})

    def test_modes_are_listed_slowest_first(self):
        self.assertEqual(dock().pump_modes, ("off", "low", "medium", "high", "max"))

    def test_speed_order_is_not_code_order(self):
        # If someone "fixes" the table into 0,1,2,3 this fails -- which is the
        # entire point of the test.
        codes = [self.codes()[name] for name in dock().pump_modes if name in self.codes()]
        self.assertNotEqual(codes, sorted(codes),
                            "pump codes are ordered -- the documented hardware "
                            "quirk has been silently 'corrected'")

    def test_frame_carries_the_device_code_not_the_ordinal(self):
        # 'low' is listed first but its device code is 2.
        self.assertEqual(dock().pump_frame("low")[4], 2)
        self.assertEqual(dock().pump_frame("high")[4], 0)

    def test_codes_read_back_to_names(self):
        d = dock()
        for name, code in self.codes().items():
            self.assertEqual(d.pump_mode_of(code), name)
        self.assertIsNone(d.pump_mode_of(9))

    def test_unknown_mode_is_rejected(self):
        with self.assertRaises(ValueError):
            dock().pump_frame("turbo")

    def test_a_raw_code_is_not_a_mode(self):
        with self.assertRaises(ValueError):
            dock().pump_frame(2)

    def test_describe_names_the_mode(self):
        d = dock()
        self.assertEqual(d.describe(d.pump_frame("max")), "pump max")
        self.assertEqual(d.describe(d.fan_frame(40)), "fan 40%")
        self.assertEqual(d.describe(d.status_frame()), "flow query")


class FanFrameTest(unittest.TestCase):

    def test_duty_is_carried_verbatim(self):
        for duty in (0, 1, 50, 99, 100):
            self.assertEqual(dock().fan_frame(duty)[3], duty)

    def test_out_of_range_is_rejected(self):
        # The dock accepts nonsense silently, so validation has to be ours.
        for bad in (-1, 101, 255):
            with self.assertRaises(ValueError, msg=f"{bad} accepted"):
                dock().fan_frame(bad)

    def test_the_range_is_advertised(self):
        self.assertEqual(dock().fan_range, (0, 100))


class InitSequenceTest(unittest.TestCase):

    def test_trailer_is_the_literal_bytes_sw(self):
        # Not a framed command; sent verbatim, and exactly once.
        self.assertEqual(dock().init_trailer(), b"sw")

    def test_init_sequence_is_four_frames(self):
        self.assertEqual(len(dock().init_frames()), 4)

    def test_init_starts_the_pump_at_medium(self):
        d = dock()
        self.assertEqual(d.init_frames()[0], d.pump_frame("medium"))
        self.assertEqual(d.default_pump, "medium")

    def test_init_sets_the_fan_it_reports(self):
        d = dock()
        self.assertEqual(d.init_frames()[1][3], d.default_fan)


class CautionTest(unittest.TestCase):

    def test_max_is_a_mode_with_a_warning(self):
        d = dock()
        self.assertIn("max", d.pump_modes)
        self.assertEqual(set(d.pump_caution), {"max"})
        self.assertIn("12 V", d.pump_caution["max"])

    def test_a_dock_says_nothing_by_default(self):
        self.assertEqual(dict(DockAdapter.pump_caution), {})


class FillTest(unittest.TestCase):
    """The maker's fill routine, as two GPL-3.0 tools for the same pump
    document it: fill mode on, fan 50 %, eight pump pulses, fill mode off."""

    def test_it_starts_by_entering_fill_mode_with_the_fan_at_half(self):
        steps = dock().prime_steps()
        self.assertEqual(steps[0].frame, bytes.fromhex("fe19010450" "0000ef"))
        self.assertEqual(steps[1].frame, dock().fan_frame(50))

    def test_eight_cycles_of_stopped_running_stopped(self):
        d = dock()
        cycles = d.prime_steps()[2:]
        self.assertEqual(len(cycles), 8 * 3)
        off, run = d.pump_frame("off"), bytes.fromhex("fe1c016403" "0000ef")
        for i in range(0, len(cycles), 3):
            self.assertEqual([s.frame for s in cycles[i:i + 3]], [off, run, off])
            self.assertEqual([s.hold_s for s in cycles[i:i + 3]], [0.5, 5.5, 2.5])

    def test_it_pulses_at_mediums_voltage_and_full_duty(self):
        run = dock().prime_steps()[3].frame
        self.assertEqual(run[4], dock().pump_frame("medium")[4])
        self.assertEqual(run[3], 100)

    def test_it_takes_about_68_seconds(self):
        self.assertAlmostEqual(sum(s.hold_s for s in dock().prime_steps()), 68.2, places=1)

    def test_the_end_frame_leaves_fill_mode(self):
        self.assertEqual(dock().prime_end(), bytes.fromhex("fe19000400" "0000ef"))

    def test_describe_names_the_fill_frames(self):
        d = dock()
        self.assertEqual(d.describe(d.prime_steps()[0].frame), "fill mode on")
        self.assertEqual(d.describe(d.prime_end()), "fill mode off")
        self.assertEqual(d.describe(d.prime_steps()[3].frame), "pump medium at 100%")

    def test_a_table_without_medium_cannot_fill(self):
        out = lpp.problems({"pump_modes": [{"name": "low", "code": 2}]}, "t")
        self.assertTrue(any("fill" in p for p in out))

    def test_a_dock_without_a_routine_has_none(self):
        class Bare(DockAdapter):
            fan_frame = pump_frame = status_frame = init_frames = lambda *a: b""
        self.assertEqual(Bare().prime_steps(), ())
        self.assertIsNone(Bare().flow_of(bytes.fromhex("fe310502ef")))


class LightTest(unittest.TestCase):
    """FE 1E 01 R G B <effect> EF, and FE 1E 00 ... off: documented by
    watercooler-manager and Uniwill Control Utility for this dock."""

    def test_the_effects_an_lct21001_runs(self):
        self.assertEqual([e.name for e in dock().light_effects_of(self.MK1)],
                         ["static", "breathe", "rainbow", "breathe_rainbow"])
        self.assertEqual(dock().light_effects_of(""), dock().light_effects_of(self.MK1))

    def test_it_is_sent_the_first_layer_alone(self):
        self.assertEqual(self.frames("breathe", "#FF0010", self.MK1), ["fe1e01ff001001ef"])
        with self.assertRaises(ValueError):
            self.frames("spiral", unit=self.MK1)

    def test_the_effects_an_lct22002_runs(self):
        self.assertEqual([(e.name, e.own_colors) for e in dock().light_effects_of(self.MK2)],
                         [("static", False), ("breathe", False), ("rainbow", True),
                          ("breathe_rainbow", True), ("spiral", False),
                          ("rotating_rainbow", True), ("fast_color_wave", False)])

    MK2, MK1 = "CoolingSystem LCT22002", "CoolingSystem LCT21001"

    def frames(self, effect, color="#000000", unit=MK2):
        return [f.hex() for f in dock().light_frames(DockLight(effect, color), unit)]

    def test_static_is_the_first_layer_alone(self):
        self.assertEqual(self.frames("static", "#00b8ff"),
                         ["fe330000000000ef", "fe1e0100b8ff00ef"])

    def test_an_effect_runs_on_both_layers(self):
        """The second layer overrides the first: with the first alone, an
        effect ran on one of the dock's lights only (seen 2026-12-17)."""
        self.assertEqual(self.frames("breathe_rainbow", "#FF0010"),
                         ["fe330000000000ef", "fe1e01ff001003ef", "fe3301ff001003ef"])

    def test_a_second_layer_only_effect_has_a_static_first_layer(self):
        self.assertEqual(self.frames("spiral", "#010203"),
                         ["fe330000000000ef", "fe1e0101020300ef", "fe3301010203" "04ef"])

    def test_off(self):
        self.assertEqual(self.frames(None, "#010203"), ["fe330000000000ef", "fe1e0000000000ef"])

    def test_the_keepalive_leaves_the_light_alone(self):
        """LibreLPP's keepalive, FE 33 00, is the second layer off: an effect
        stopped within 30 s of being set."""
        self.assertNotEqual(dock().status_frame()[1], 0x33)

    def test_the_connect_sequence_is_librelpp_s(self):
        """Its light frame, then FE 33 00, as LibreLPP sent them."""
        d = dock()
        self.assertEqual(d.default_light, DockLight("static", "#00B8FF"))
        self.assertEqual([f.hex() for f in d.init_frames()[2:]],
                         ["fe1e0100b8ff00ef", "fe330000000000ef"])

    def test_refused(self):
        with self.assertRaises(ValueError):
            dock().light_frames(DockLight("lava", "#000000"), self.MK2)
        for color in ("#00B8F", "00B8FF0", "#GG0000", None):
            with self.assertRaises(ValueError):
                DockLight("static", color)

    def test_described(self):
        d = dock()
        self.assertEqual([d.describe(f) for f in d.light_frames(DockLight("breathe", "#0102ab"), self.MK2)],
                         ["light layer off", "light breathe #0102AB", "light layer breathe #0102AB"])
        self.assertEqual(d.describe(d.light_frames(DockLight(None), self.MK2)[-1]), "light off")

    def test_a_repeated_effect_code_is_a_problem(self):
        data = {"pump_modes": [{"name": "medium", "code": 3}],
                "light": {"default": {"effect": "a", "color": "#000000"},
                          "effects": [{"name": "a", "code": 0, "label": "A"},
                                      {"name": "b", "code": 0, "label": "B"}]}}
        self.assertTrue(lpp.problems(data, "x"))

    def test_effects_may_share_a_code_with_another_layer(self):
        data = {"pump_modes": [{"name": "medium", "code": 3}],
                "light": {"default": {"effect": "a", "color": "#000000"},
                          "effects": [{"name": "a", "code": 0, "label": "A"},
                                      {"name": "b", "code": 0, "layer": 4, "label": "B"},
                                      {"name": "c", "layer": 5, "label": "C"}]}}
        self.assertEqual(lpp.problems(data, "x"), [])

    def test_a_default_with_no_code_is_a_problem(self):
        data = {"pump_modes": [{"name": "medium", "code": 3}],
                "light": {"default": {"effect": "c", "color": "#000000"},
                          "effects": [{"name": "c", "layer": 5, "label": "C"}]}}
        self.assertTrue(any("default" in p for p in lpp.problems(data, "x")))

    def test_a_default_that_isn_t_an_effect_is_a_problem(self):
        data = {"pump_modes": [{"name": "medium", "code": 3}],
                "light": {"default": {"effect": "spiral", "color": "#000000"},
                          "effects": [{"name": "a", "code": 0, "label": "A"}]}}
        self.assertTrue(any("default" in p for p in lpp.problems(data, "x")))

    def test_a_dock_without_a_light_has_none(self):
        class Bare(DockAdapter):
            fan_frame = pump_frame = status_frame = init_frames = lambda *a: b""
        self.assertEqual(Bare().light_effects, ())
        self.assertIsNone(Bare().default_light)
        with self.assertRaises(ValueError):
            Bare().light_frames(DockLight("static"), "")


class FlowTest(unittest.TestCase):

    def test_state_02_is_coolant_flowing(self):
        self.assertIs(dock().flow_of(bytes.fromhex("fe310502ef")), True)

    def test_any_other_state_is_not(self):
        for state in ("01", "03", "04"):
            self.assertIs(dock().flow_of(bytes.fromhex(f"fe3105{state}ef")), False)

    def test_the_padded_eight_byte_shape_and_the_query_reply_count(self):
        self.assertIs(dock().flow_of(bytes.fromhex("fe32050200" "0000ef")), True)

    def test_anything_else_is_not_a_flow_report(self):
        d = dock()
        for n in (b"MCU F/W Version: 2.0.0.4", bytes.fromhex("fe330000ef"),
                  bytes.fromhex("fe3105"), b""):
            self.assertIsNone(d.flow_of(n))


if __name__ == "__main__":
    unittest.main()
