# SPDX-License-Identifier: MIT
"""Named fan profiles: the machine's curves and the user's, by name.

The rules under test:
- the machine's come first and can't be overwritten or deleted;
- the user's are checked against the machine's limits on the way in, and
  again on the way out: one that no longer fits isn't offered;
- the profile in force is the one whose curves are in force, and none
  while the fans are the system's.
"""

import unittest

from hydroc.performance import fans, power
from tests.engine.stub_machine import CURVE, StubPower

CURVE_L = [list(p) for p in CURVE]
HUSH = [[0, 0, 0], [50, 45, 30], [70, 65, 60], [85, 80, 100]]
SPEC = StubPower().fan_curves()


class Profiles(unittest.TestCase):

    def test_the_machines_then_the_users(self):
        prof = {fans.PROFILES_KEY: {"Hush": {"cpu": HUSH, "gpu": HUSH}}}
        got = fans.profiles(SPEC, prof)
        self.assertEqual([(p["name"], p["builtin"]) for p in got],
                         [("quiet", True), ("Hush", False)])
        self.assertEqual(got[0]["curves"], {"cpu": CURVE_L, "gpu": CURVE_L})

    def test_one_that_no_longer_fits_isnt_offered(self):
        prof = {fans.PROFILES_KEY: {"Bad": {"cpu": [[0, 0, 0]], "gpu": HUSH},
                                    "Half": {"cpu": HUSH},
                                    "Junk": 3}}
        self.assertEqual([p["name"] for p in fans.profiles(SPEC, prof)], ["quiet"])

    def test_save_checks_and_copies(self):
        prof = {"x": 1}
        out = fans.save_curves(SPEC, prof, " Hush ", {"cpu": HUSH, "gpu": HUSH})
        self.assertEqual(prof, {"x": 1})
        self.assertEqual(out[fans.PROFILES_KEY], {"Hush": {"cpu": HUSH, "gpu": HUSH}})

    def test_save_replaces_the_users_by_name_any_case(self):
        out = fans.save_curves(SPEC, {}, "Hush", {"cpu": HUSH, "gpu": HUSH})
        out = fans.save_curves(SPEC, out, "HUSH", {"cpu": CURVE_L, "gpu": HUSH})
        self.assertEqual(list(out[fans.PROFILES_KEY]), ["HUSH"])

    def test_refusals(self):
        good = {"cpu": HUSH, "gpu": HUSH}
        for name, curves in (("Quiet", good), ("", good), ("x" * 41, good),
                             ("A", {"cpu": HUSH}), ("A", {"cpu": HUSH, "gpu": [[0, 0, 0]]}),
                             ("A", {"cpu": HUSH, "gpu": [[0, 0, 0], [50, 60, 30], [90, 80, 100]]})):
            with self.subTest(name=name), self.assertRaises(fans.CurveError):
                fans.save_curves(SPEC, {}, name, curves)
        with self.assertRaises(fans.CurveError):
            fans.delete_curves({}, "quiet")

    def test_delete(self):
        prof = {fans.PROFILES_KEY: {"Hush": {"cpu": HUSH, "gpu": HUSH}}}
        self.assertEqual(fans.delete_curves(prof, "Hush")[fans.PROFILES_KEY], {})

    def test_the_one_in_force(self):
        prof = {fans.PROFILES_KEY: {"Hush": {"cpu": HUSH, "gpu": HUSH}}}
        self.assertEqual(fans.active(SPEC, prof, {"cpu": HUSH, "gpu": HUSH}), "Hush")
        self.assertEqual(fans.active(SPEC, prof, {"cpu": CURVE_L, "gpu": CURVE_L}), "quiet")
        self.assertIsNone(fans.active(SPEC, prof, {"cpu": HUSH, "gpu": CURVE_L}))


class Status(unittest.TestCase):

    def test_fan_status_lists_them_and_names_the_one_in_force(self):
        m = StubPower()
        prof = {"fan_curve_system": False, "fan_curve_cpu": HUSH, "fan_curve_gpu": HUSH,
                fans.PROFILES_KEY: {"Hush": {"cpu": HUSH, "gpu": HUSH}}}
        out = power.fan_status(m, prof, {})
        self.assertEqual([p["name"] for p in out["profiles"]], ["quiet", "Hush"])
        self.assertEqual(out["active_profile"], "Hush")

    def test_none_in_force_while_the_fans_are_the_systems(self):
        prof = {"fan_curve_cpu": CURVE_L, "fan_curve_gpu": CURVE_L}
        self.assertIsNone(power.fan_status(StubPower(), prof, {})["active_profile"])


if __name__ == "__main__":
    unittest.main()
