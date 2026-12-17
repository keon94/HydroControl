# SPDX-License-Identifier: MIT
"""The battery's charge and rate between the EC's steps
(hydroc/battery/estimate.py)."""

import unittest

from hydroc.battery import estimate
from hydroc.battery.estimate import ChargeEstimator
from hydroc.battery.models import ChargeEstimate

FULL, STEP = 6400, 64                     # the G2's: whole percent of 6400 mAh


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self) -> float:
        return self.t


def reading(charge: float, status: str = "Charging", current: int = 2006) -> dict:
    return {"charge_now_mah": charge, "status": status, "current_ma": current,
            "charge_full_mah": FULL}


class Estimate(unittest.TestCase):

    def setUp(self):
        self.clock = Clock()
        self.est = ChargeEstimator(samples=50, clock=self.clock)

    def at(self, t: float, charge: float, **kw) -> ChargeEstimate:
        self.clock.t = t
        return self.est.observe(reading(charge, **kw))

    def test_until_two_steps_the_ecs_current(self):
        first = self.at(0, 3584)
        self.assertEqual((first.charge_mah, first.rate_ma, first.samples), (3584, 2006, 0))
        self.assertAlmostEqual(self.at(36, 3584).charge_mah, 3584 + 2006 * 36 / 3600)
        stepped = self.at(50, 3648)                 # the first step seen: when, unknown
        self.assertEqual((stepped.charge_mah, stepped.samples), (3648, 0))

    def test_a_step_over_the_time_since_the_last_is_a_sample(self):
        self.at(0, 3584)
        self.at(50, 3648)
        got = self.at(50 + 115, 3712)
        self.assertEqual(got.samples, 1)
        self.assertAlmostEqual(got.rate_ma, STEP / (115 / 3600))
        half = self.at(50 + 115 + 57.5, 3712)
        self.assertAlmostEqual(half.charge_mah, 3712 + STEP / 2)

    def test_never_more_than_a_step_from_what_the_ec_says(self):
        self.at(0, 3584)
        self.at(50, 3648)
        self.at(165, 3712)
        self.assertEqual(self.at(10_000, 3712).charge_mah, 3712 + STEP)

    def test_averaged_over_up_to_the_samples_set(self):
        t, charge = 0.0, 3000
        self.at(t, charge)
        for _ in range(60):
            t, charge = t + 100, charge + STEP
            got = self.at(t, charge)
        self.assertEqual(got.samples, 50)
        self.assertAlmostEqual(got.rate_ma, STEP / (100 / 3600))
        slower = self.at(t + 200, charge + STEP)     # one slow step moves it by 2/51 of the gap
        self.assertAlmostEqual(slower.rate_ma, 2304 + 2 / 51 * (1152 - 2304))

    def test_turning_starts_again_from_the_ecs_current(self):
        self.at(0, 3584)
        self.at(50, 3648)
        self.at(165, 3712)
        got = self.at(170, 3712, status="Discharging", current=2500)
        self.assertEqual((got.rate_ma, got.samples, got.charge_mah), (-2500, 0, 3712))

    def test_draining_the_rate_is_negative(self):
        self.at(0, 4032, status="Discharging", current=2100)
        self.at(30, 3968, status="Discharging", current=2100)
        got = self.at(140, 3904, status="Discharging", current=2100)
        self.assertAlmostEqual(got.rate_ma, -STEP / (110 / 3600))
        self.assertLess(self.at(195, 3904, status="Discharging").charge_mah, 3904)

    def test_neither_charging_nor_draining_holds_still(self):
        got = self.at(0, FULL, status="Full", current=0)
        self.assertEqual((got.charge_mah, got.rate_ma), (FULL, 0.0))
        self.assertEqual(self.at(500, FULL, status="Full").charge_mah, FULL)

    def test_no_battery_no_estimate(self):
        self.assertEqual(self.est.observe({}), ChargeEstimate())
        self.assertEqual(ChargeEstimate().telemetry(),
                         {"est_charge_mah": None, "est_rate_ma": None, "est_samples": 0})


class Config(unittest.TestCase):

    def test_the_samples_from_app_yaml(self):
        self.assertEqual(estimate.ema_samples(), 50)

    def test_a_broken_file_the_fallback(self):
        estimate.appconfig.load.cache_clear()
        self.addCleanup(estimate.appconfig.load.cache_clear)
        self.assertEqual(estimate.ema_samples("/nonexistent.yaml"), estimate.FALLBACK_SAMPLES)


if __name__ == "__main__":
    unittest.main()
