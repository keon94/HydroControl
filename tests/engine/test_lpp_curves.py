# SPDX-License-Identifier: MIT
"""hydroc.lpp.curves: the dock's fan and pump as curves of temperature."""

import unittest

from vendors.models import Reading

from hydroc.lpp import curves
from hydroc.lpp.models import Curve, CurvePoint, DockCurves

MODES = ("low", "medium", "high", "max")
FAN = [[30, 20], [60, 50], [80, 100]]
PUMP = [[30, "low"], [50, "medium"], [70, "high"]]


class Checking(unittest.TestCase):

    def test_a_fan_curve(self):
        c = curves.check_fan(FAN)
        self.assertEqual(c.points[1], CurvePoint(60, 50))
        self.assertEqual(c.hysteresis_c, curves.HYSTERESIS_C)

    def test_with_its_hysteresis(self):
        c = curves.check_fan({"points": FAN, "hysteresis_c": 6})
        self.assertEqual(c.hysteresis_c, 6)

    def test_hysteresis_out_of_range_refused(self):
        for h in (-1, curves.HYSTERESIS_MAX_C + 1, 2.5, True):
            with self.subTest(h=h), self.assertRaises(curves.CurveError):
                curves.check_fan({"points": FAN, "hysteresis_c": h})

    def test_temperatures_are_whole_degrees_from_30_to_100(self):
        for bad in ([[29, 20]], [[101, 20]], [[45.5, 20]]):
            with self.subTest(bad=bad), self.assertRaises(curves.CurveError):
                curves.check_fan(bad)
        curves.check_fan([[30, 20], [100, 100]])

    def test_temperatures_ascend(self):
        with self.assertRaises(curves.CurveError):
            curves.check_fan([[50, 20], [50, 30]])

    def test_hotter_is_never_slower(self):
        with self.assertRaises(curves.CurveError):
            curves.check_fan([[30, 50], [60, 40]])
        with self.assertRaises(curves.CurveError):
            curves.check_pump([[30, "high"], [60, "medium"]], MODES)

    def test_percent_within_the_fans_range(self):
        with self.assertRaises(curves.CurveError):
            curves.check_fan([[30, 101]])
        with self.assertRaises(curves.CurveError):
            curves.check_fan([[30, 20]], fan_range=(25, 100))

    def test_pump_takes_its_modes_only(self):
        with self.assertRaises(curves.CurveError):
            curves.check_pump([[30, "turbo"]], MODES)

    def test_point_count(self):
        with self.assertRaises(curves.CurveError):
            curves.check_fan([])
        with self.assertRaises(curves.CurveError):
            curves.check_fan([[30 + i, 50] for i in range(curves.MAX_POINTS + 1)])

    def test_defaults_pass_their_own_checks(self):
        curves.check_fan(curves.as_dict(curves.default_fan()))
        p = curves.default_pump(MODES)
        curves.check_pump(curves.as_dict(p), MODES)
        self.assertEqual([q.value for q in p.points], list(MODES))


OFF_MODES = ("off",) + MODES


class PumpOff(unittest.TestCase):

    def check(self, pts):
        return curves.check_pump({"points": pts, "hysteresis_c": 3}, OFF_MODES, "off")

    def test_off_at_the_cool_end(self):
        c = self.check([[30, "off"], [50, "low"], [70, "high"]])
        self.assertEqual(curves.pump_at(c.points, 40), "off")
        self.assertEqual(curves.pump_at(c.points, 55), "low")

    def test_a_curve_may_not_end_off(self):
        with self.assertRaisesRegex(curves.CurveError, "however hot"):
            self.check([[30, "off"]])

    def test_the_pump_must_start_by_60(self):
        self.check([[30, "off"], [60, "low"]])
        with self.assertRaisesRegex(curves.CurveError, "on again by 60"):
            self.check([[30, "off"], [61, "low"]])

    def test_without_an_off_mode_off_is_refused(self):
        with self.assertRaises(curves.CurveError):
            curves.check_pump([[30, "off"], [50, "low"]], MODES)

    def test_the_default_curve_never_stops_the_pump(self):
        c = curves.default_pump(OFF_MODES, "off")
        self.assertNotIn("off", [p.value for p in c.points])


class Reading_(unittest.TestCase):

    def test_fan_on_the_lines_between_points(self):
        c = curves.check_fan(FAN).points
        self.assertEqual(curves.fan_at(c, 20), 20)       # below: the first
        self.assertEqual(curves.fan_at(c, 45), 35)
        self.assertEqual(curves.fan_at(c, 70), 75)
        self.assertEqual(curves.fan_at(c, 95), 100)      # above: the last

    def test_pump_in_steps(self):
        c = curves.check_pump(PUMP, MODES).points
        self.assertEqual(curves.pump_at(c, 25), "low")
        self.assertEqual(curves.pump_at(c, 49.9), "low")
        self.assertEqual(curves.pump_at(c, 50), "medium")
        self.assertEqual(curves.pump_at(c, 99), "high")

    def test_the_hotter_of_cpu_and_gpu(self):
        rs = [Reading("cpu_temp", "CPU", "°C", 61.0), Reading("gpu_temp", "GPU", "°C", 70.0),
              Reading("fan1", "Fan", "RPM", 3000)]
        self.assertEqual(curves.hottest(rs), 70.0)
        self.assertEqual(curves.hottest([Reading("cpu_temp", "CPU", "°C", None)]), None)


class Following(unittest.TestCase):

    def dock(self, h=3):
        return DockCurves(curves.check_fan({"points": [[30, 20], [50, 40], [70, 80]],
                                            "hysteresis_c": h}),
                          curves.check_pump(PUMP, MODES))

    def test_up_at_once_down_after_the_hysteresis(self):
        f, d = curves.Follower(), self.dock()
        self.assertEqual(f.targets(d, 50), (40, "medium"))
        self.assertEqual(f.targets(d, 48), (40, "medium"))     # within 3 °C: held
        self.assertEqual(f.targets(d, 47), (40, "medium"))     # 47 + 3 = 50
        self.assertEqual(f.targets(d, 46), (39, "low"))        # read at 49
        self.assertEqual(f.targets(d, 60), (60, "medium"))     # up at once

    def test_each_curve_its_own_hysteresis(self):
        f, d = curves.Follower(), self.dock(h=0)
        f.targets(d, 50)
        self.assertEqual(f.targets(d, 49), (39, "medium"))     # fan: none; pump: 3

    def test_the_systems_is_none(self):
        f = curves.Follower()
        self.assertEqual(f.targets(DockCurves(), 80), (None, None))


class State(unittest.TestCase):

    def load(self, saved):
        return curves.from_state(saved, (0, 100), MODES, {2: "low"}.get)

    def test_round_trip(self):
        d = DockCurves(curves.check_fan({"points": FAN, "hysteresis_c": 5}), None)
        got, problems = self.load(curves.to_state(d))
        self.assertEqual((got, problems), (d, []))

    def test_a_fixed_fan_and_pump_of_old_become_flat_curves(self):
        got, _ = self.load({"fan": 25, "pump": "low", "address": "x"})
        self.assertEqual(got.fan, Curve((CurvePoint(30, 25),), curves.HYSTERESIS_C))
        self.assertEqual(got.pump.points, (CurvePoint(30, "low"),))

    def test_a_raw_pump_code_older_still(self):
        got, _ = self.load({"pump": 2})
        self.assertEqual(got.pump.points, (CurvePoint(30, "low"),))

    def test_saved_as_the_systems_stays_so(self):
        got, _ = self.load({"fan": 25, "fan_curve": None, "pump_curve": None})
        self.assertEqual(got, DockCurves())

    def test_a_bad_curve_is_the_systems_and_said(self):
        got, problems = self.load({"fan_curve": [[10, 20]]})
        self.assertIsNone(got.fan)
        self.assertEqual(len(problems), 1)


if __name__ == "__main__":
    unittest.main()
