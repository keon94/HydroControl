# SPDX-License-Identifier: MIT
"""The battery's charge and rate between the EC's steps
(engine/battery/estimate.py)."""

import os
import tempfile
import unittest

from engine.battery import estimate
from engine.battery.estimate import ChargeEstimator
from engine.battery.models import ChargeEstimate, SampleBounds
from engine.core import appconfig
from tests.engine.daemon_stub import client, make_daemon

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

    def tearDown(self):
        estimate.appconfig.load.cache_clear()

    def test_the_apps_own(self):
        self.assertEqual(estimate.bounds(), SampleBounds(min=1, max=50, default=5))

    def test_a_broken_file_the_fallback(self):
        with self.assertLogs(estimate.log, "ERROR"):
            self.assertEqual(estimate.bounds("/nonexistent.yaml"), estimate.FALLBACK)

    def test_a_default_out_of_its_bounds_the_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "app.yaml")
            with open(appconfig.APP_CONFIG) as src, open(path, "w") as fh:
                fh.write(src.read().replace("default: 5 }", "default: 80 }"))
            with self.assertLogs(estimate.log, "ERROR"):
                self.assertEqual(estimate.bounds(path), estimate.FALLBACK)


class Fewer(unittest.TestCase):
    """Fewer samples picked while running: the average so far is kept."""

    def test_the_average_kept_and_weighed_as_from_fewer(self):
        clock = Clock()
        est = ChargeEstimator(samples=50, clock=clock)
        for t, charge in ((0, 3000), (100, 3064), (200, 3128), (300, 3192), (400, 3256)):
            clock.t = t
            got = est.observe(reading(charge))
        self.assertEqual(got.samples, 3)
        est.set_samples(2)
        clock.t = 600
        got = est.observe(reading(3320))
        self.assertEqual(got.samples, 2)
        self.assertAlmostEqual(got.rate_ma, 2304 + 2 / 3 * (1152 - 2304))


class Picked(unittest.TestCase):
    """The daemon's setting, its route, and the estimator it drives."""

    def setUp(self):
        self.d = make_daemon()
        self.client = client(self.d)

    def test_none_picked_is_the_default(self):
        self.d.charge_samples.start()
        got = self.client.get("/api/state").json()["charge_estimate"]
        self.assertEqual(got, {"samples": 5, "min": 1, "max": 50, "default": 5})
        self.assertEqual(self.d.charge._max, 5)

    def test_picked_is_saved_and_in_force_at_once(self):
        r = self.client.post("/api/charge-estimate", json={"samples": 8})
        self.assertEqual(r.status_code, 200, r.json())
        self.assertEqual(r.json()["charge_estimate"]["samples"], 8)
        self.assertEqual(self.d.profiles.profile[estimate.PROFILE_KEY], 8)
        self.assertEqual(self.d.charge._max, 8)

    def test_out_of_bounds_or_not_a_number_is_refused_and_nothing_saved(self):
        for body in ({"samples": 0}, {"samples": 51}, {"samples": "five"}, {"samples": 5.5},
                     {"samples": True}, {}):
            self.assertEqual(self.client.post("/api/charge-estimate", json=body).status_code, 400, body)
        self.assertNotIn(estimate.PROFILE_KEY, self.d.profiles.profile)

    def test_a_saved_one_out_of_bounds_is_the_default(self):
        self.d.profiles.profile[estimate.PROFILE_KEY] = 200      # the bounds moved since
        self.d.charge_samples.start()
        self.assertEqual(self.d.charge._max, 5)

    def test_it_needs_the_token(self):
        bare = client(self.d, token=False)
        self.assertEqual(bare.post("/api/charge-estimate", json={"samples": 8}).status_code, 403)


if __name__ == "__main__":
    unittest.main()
