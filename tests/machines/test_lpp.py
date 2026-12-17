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
                         bytes([0xFE, 0x33, 0, 0, 0, 0, 0, 0xEF]))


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
        self.assertEqual(d.describe(d.status_frame()), "status")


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


if __name__ == "__main__":
    unittest.main()
