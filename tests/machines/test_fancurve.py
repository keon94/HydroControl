# SPDX-License-Identifier: MIT
"""What may go into the EC's fan tables (vendors/chassis/uniwill/fancurve.py).

The hazard is one register write away: the tables ship empty, and a table
that commands zero hands the fans nothing. No variant offers fan curves yet,
so this pins the rules, and checks the tables config/ records against them.
"""

import unittest

from vendors import loader
from vendors.chassis.uniwill import fancurve as fc


def _recorded() -> dict:
    """Every fan table in config/, by "<variant>.<mode>.<fan>"."""
    out = {}
    for key, v in loader.load().variants.items():
        for mode, pair in ((v.data["ec"].get("defaults") or {}).get("fan_curves") or {}).items():
            for fan, curve in pair.items():
                out[f"{key}.{mode}.{fan}"] = curve
    return out


RECORDED = _recorded()
GOOD = next(iter(RECORDED.values()))


class ValidateTest(unittest.TestCase):

    def test_there_are_recorded_tables_to_check(self):
        self.assertTrue(RECORDED)

    def test_every_recorded_table_is_valid(self):
        for name, curve in RECORDED.items():
            with self.subTest(name):
                fc.validate(curve, name)

    def test_a_zero_duty_point_at_temperature_is_rejected(self):
        """Index 0 is the off band and may be zero; anywhere else it is a
        fan-stop waiting for the wrong temperature."""
        bad = [list(p) for p in GOOD]
        bad[4][2] = 0
        with self.assertRaises(fc.CurveError) as cm:
            fc.validate(bad)
        self.assertIn("fan-stop", str(cm.exception))

    def test_zero_duty_in_the_off_band_is_allowed(self):
        ok = [list(p) for p in GOOD]
        ok[0] = [ok[0][0], 0, 0]
        fc.validate(ok)

    def test_duty_below_the_floor_is_rejected(self):
        bad = [list(p) for p in GOOD]
        bad[0][2] = fc.MIN_DUTY - 1
        with self.assertRaises(fc.CurveError):
            fc.validate(bad)

    def test_duty_must_not_decrease_with_temperature(self):
        bad = [list(p) for p in GOOD]
        bad[5][2] = bad[4][2] - 5
        with self.assertRaises(fc.CurveError):
            fc.validate(bad)

    def test_temperatures_must_not_decrease(self):
        bad = [list(p) for p in GOOD]
        bad[5][0] = bad[4][0] - 1
        with self.assertRaises(fc.CurveError):
            fc.validate(bad)

    def test_a_point_without_hysteresis_is_rejected(self):
        bad = [list(p) for p in GOOD]
        bad[3][1] = bad[3][0]
        with self.assertRaises(fc.CurveError):
            fc.validate(bad)

    def test_wrong_length_is_rejected(self):
        with self.assertRaises(fc.CurveError):
            fc.validate(GOOD[:8])

    def test_an_all_zero_table_is_rejected(self):
        # Exactly what a cold-booted machine has in its tables.
        with self.assertRaises(fc.CurveError):
            fc.validate([[0, 0, 0]] * fc.TABLE_LEN)

    def test_an_all_marker_table_is_rejected(self):
        with self.assertRaises(fc.CurveError):
            fc.validate([[fc.UNUSED, fc.UNUSED, 50]] * fc.TABLE_LEN)

    def test_a_real_point_after_the_end_marker_is_rejected(self):
        bad = [list(p) for p in GOOD]
        end = next(i for i, p in enumerate(bad) if p[0] == fc.UNUSED)
        bad[end + 1] = [90, 85, 100]
        with self.assertRaises(fc.CurveError):
            fc.validate(bad)


if __name__ == "__main__":
    unittest.main()
