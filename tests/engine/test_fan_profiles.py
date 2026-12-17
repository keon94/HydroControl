# SPDX-License-Identifier: MIT
"""Named fan profiles: the machine's curves and the user's, by name, a list
of them for each cooling.

The rules under test:
- the machine's come first, are the same in every cooling, and can't be
  overwritten, renamed or deleted;
- the user's belong to one cooling: made, changed, renamed and deleted
  there, the other coolings' left as they are;
- they're checked against the machine's limits on the way in, and again on
  the way out: one that no longer fits isn't offered;
- the profile in force is the one of the cooling in force whose curves are
  in force, and none while the fans are the system's;
- those saved across coolings, before, are split into one in each.
"""

import unittest

from hydroc.fans import profiles as fp
from hydroc.fans import status as fanstatus
from hydroc.fans.curves import CurveError
from tests.engine.stub_machine import CURVE, StubPower

CURVE_L = [list(p) for p in CURVE]
HUSH = [[0, 0, 0], [50, 45, 30], [70, 65, 60], [85, 80, 100]]
CALM = [[0, 0, 0], [60, 55, 30], [80, 75, 60], [90, 85, 100]]
SPEC = StubPower().fan_curves()
BOTH = ["air", "water"]


def two(c) -> dict:
    return {"cpu": c, "gpu": c}


def hush_calm() -> dict:
    """Hush on air, Calm in water."""
    return {fp.KEY: {"air": {"Hush": two(HUSH)}, "water": {"Calm": two(CALM)}}}


def names(prof: dict, cooling: str) -> list[str]:
    return [p["name"] for p in fp.profiles(SPEC, prof, cooling)]


class Profiles(unittest.TestCase):

    def test_the_machines_then_the_coolings_own(self):
        got = fp.profiles(SPEC, hush_calm(), "air")
        self.assertEqual([(p["name"], p["builtin"]) for p in got],
                         [("quiet", True), ("Hush", False)])
        self.assertEqual(got[0]["curves"], two(CURVE_L))
        self.assertEqual(got[1]["curves"], two(HUSH))
        self.assertEqual(names(hush_calm(), "water"), ["quiet", "Calm"])

    def test_a_cooling_with_none_has_the_machines(self):
        self.assertEqual(names(hush_calm(), "ice"), ["quiet"])
        self.assertEqual(names({}, "air"), ["quiet"])
        self.assertEqual(names({fp.KEY: 3}, "air"), ["quiet"])

    def test_curves_of_one_cooling_only(self):
        self.assertEqual(fp.curves_of(SPEC, hush_calm(), "Hush", "air"), two(HUSH))
        self.assertIsNone(fp.curves_of(SPEC, hush_calm(), "Hush", "water"))
        self.assertEqual(fp.curves_of(SPEC, hush_calm(), "quiet", "water"), two(CURVE_L))

    def test_one_that_no_longer_fits_isnt_offered(self):
        prof = {fp.KEY: {"air": {"Bad": {"cpu": [[0, 0, 0]], "gpu": HUSH},
                                 "Half": {"cpu": HUSH}, "Junk": 3,
                                 "Good": two(HUSH)}}}
        self.assertEqual(names(prof, "air"), ["quiet", "Good"])


class Save(unittest.TestCase):

    def test_a_new_one_is_in_its_cooling_only(self):
        prof = {"x": 1}
        out, name = fp.save(SPEC, prof, " Hush ", two(HUSH), cooling="air")
        self.assertEqual(name, "Hush")
        self.assertEqual(prof, {"x": 1})
        self.assertEqual(out[fp.KEY], {"air": {"Hush": two(HUSH)}})
        self.assertEqual(names(out, "water"), ["quiet"])

    def test_again_changes_it_the_same_name_elsewhere_left(self):
        out, _ = fp.save(SPEC, hush_calm(), "Hush", two(HUSH), cooling="water")
        out, _ = fp.save(SPEC, out, "hush", two(CALM), cooling="air")
        self.assertEqual(out[fp.KEY]["air"], {"hush": two(CALM)})
        self.assertEqual(out[fp.KEY]["water"], {"Calm": two(CALM), "Hush": two(HUSH)})

    def test_new_refuses_a_name_taken_in_its_cooling_only(self):
        with self.assertRaises(CurveError):
            fp.save(SPEC, hush_calm(), "HUSH", two(CALM), cooling="air", new=True)
        out, _ = fp.save(SPEC, hush_calm(), "Hush", two(CALM), cooling="water", new=True)
        self.assertIn("Hush", out[fp.KEY]["water"])

    def test_refusals(self):
        good = two(HUSH)
        for name, curves in (("Quiet", good), ("", good), ("x" * 41, good),
                             ("A", {"cpu": HUSH}), ("A", {"cpu": HUSH, "gpu": [[0, 0, 0]]}),
                             ("A", {"cpu": HUSH, "gpu": [[0, 0, 0], [50, 60, 30], [90, 80, 100]]})):
            with self.subTest(name=name), self.assertRaises(CurveError):
                fp.save(SPEC, {}, name, curves, cooling="air")


class RenameDelete(unittest.TestCase):

    def test_rename_in_its_place_in_its_cooling(self):
        prof = {fp.KEY: {"air": {"A": two(HUSH), "B": two(CALM)},
                         "water": {"A": two(CALM)}}, fp.LAST_KEY: "A"}
        out, to = fp.rename(SPEC, prof, "A", " Soft ", cooling="air")
        self.assertEqual(to, "Soft")
        self.assertEqual(list(out[fp.KEY]["air"]), ["Soft", "B"])
        self.assertEqual(out[fp.KEY]["water"], {"A": two(CALM)})
        self.assertEqual(out[fp.LAST_KEY], "Soft")
        self.assertEqual(prof[fp.LAST_KEY], "A")

    def test_rename_refusals(self):
        prof = {fp.KEY: {"air": {"A": two(HUSH), "B": two(CALM)}}}
        for name, to in (("quiet", "X"), ("A", "Quiet"), ("A", "b"), ("Nope", "X"), ("A", "")):
            with self.subTest(name=name, to=to), self.assertRaises(CurveError):
                fp.rename(SPEC, prof, name, to, cooling="air")
        with self.assertRaises(CurveError):
            fp.rename(SPEC, prof, "A", "X", cooling="water")
        out, to = fp.rename(SPEC, prof, "A", "a", cooling="air")    # its own name, recased
        self.assertEqual(list(out[fp.KEY]["air"]), ["a", "B"])

    def test_delete_in_its_cooling_only(self):
        prof = {fp.KEY: {"air": {"A": two(HUSH)}, "water": {"A": two(CALM)}}}
        out = fp.delete(prof, "A", cooling="air")
        self.assertEqual(out[fp.KEY], {"air": {}, "water": {"A": two(CALM)}})
        self.assertIn("A", prof[fp.KEY]["air"])
        for name, cooling in (("quiet", "air"), ("Nope", "air"), ("A", "ice")):
            with self.subTest(name=name), self.assertRaises(CurveError):
                fp.delete(prof, name, cooling=cooling)


class InForce(unittest.TestCase):

    def test_by_its_curves_in_the_cooling(self):
        prof = hush_calm()
        self.assertEqual(fp.active(SPEC, prof, two(HUSH), "air"), "Hush")
        self.assertEqual(fp.active(SPEC, prof, two(CALM), "water"), "Calm")
        self.assertIsNone(fp.active(SPEC, prof, two(CALM), "air"))
        self.assertEqual(fp.active(SPEC, prof, two(CURVE_L), "water"), "quiet")
        self.assertIsNone(fp.active(SPEC, prof, {"cpu": HUSH, "gpu": CURVE_L}, "air"))

    def test_two_alike_is_the_one_last_put_in_force(self):
        prof = {fp.KEY: {"air": {"Mine": two(CURVE_L)}}}
        self.assertEqual(fp.active(SPEC, prof, two(CURVE_L), "air"), "quiet")
        prof[fp.LAST_KEY] = "Mine"
        self.assertEqual(fp.active(SPEC, prof, two(CURVE_L), "air"), "Mine")


class Upgrade(unittest.TestCase):
    """Those saved across coolings ("fan_profiles"), split into each."""

    def test_each_cooling_gets_its_curves_under_the_same_name(self):
        prof = {fp.LEGACY_KEY: {"Hush": {"cooling": {"air": two(HUSH), "water": two(CALM)}},
                                "Flat": two(HUSH),
                                "AirOnly": {"cooling": {"air": two(CALM)}}},
                fp.LEGACY_FOR_KEY: {"water": "Hush"}, "x": 1}
        out = fp.upgrade(prof, BOTH)
        self.assertNotIn(fp.LEGACY_KEY, out)
        self.assertEqual(out[fp.LEGACY_FOR_KEY], {"water": "Hush"})   # the presets' to take
        self.assertEqual(out[fp.KEY]["air"], {"Hush": two(HUSH), "Flat": two(HUSH),
                                              "AirOnly": two(CALM)})
        self.assertEqual(out[fp.KEY]["water"], {"Hush": two(CALM), "Flat": two(HUSH),
                                                "AirOnly": two(CALM)})
        self.assertEqual(out["x"], 1)
        self.assertIn(fp.LEGACY_KEY, prof)

    def test_one_already_in_a_cooling_is_kept(self):
        prof = {fp.KEY: {"air": {"Hush": two(CALM)}},
                fp.LEGACY_KEY: {"Hush": two(HUSH)}}
        out = fp.upgrade(prof, BOTH)
        self.assertEqual(out[fp.KEY], {"air": {"Hush": two(CALM)},
                                       "water": {"Hush": two(HUSH)}})

    def test_nothing_to_upgrade_is_the_same_profile(self):
        prof = hush_calm()
        self.assertIs(fp.upgrade(prof, BOTH), prof)


class Status(unittest.TestCase):

    def test_fan_status_lists_each_coolings_and_names_the_one_in_force(self):
        m = StubPower()
        prof = {"fan_curve_system": False, "fan_curve_cpu": CALM, "fan_curve_gpu": CALM,
                **hush_calm()}
        out = fanstatus.fan_status(m, prof, {}, cooling="water", coolings=BOTH)
        self.assertEqual([p["name"] for p in out["profiles"]], ["quiet", "Calm"])
        self.assertEqual({c: [p["name"] for p in ps] for c, ps in out["by_cooling"].items()},
                         {"water": ["quiet", "Calm"], "air": ["quiet", "Hush"]})
        self.assertEqual(out["active_profile"], "Calm")
        self.assertIsNone(fanstatus.fan_status(m, prof, {}, cooling="air")["active_profile"])

    def test_none_in_force_while_the_fans_are_the_systems(self):
        prof = {"fan_curve_cpu": CURVE_L, "fan_curve_gpu": CURVE_L}
        self.assertIsNone(fanstatus.fan_status(StubPower(), prof, {})["active_profile"])
        self.assertIsNone(fanstatus.fan_intent(SPEC, prof))
        self.assertEqual(fanstatus.fan_intent(SPEC, {**prof, "fan_curve_system": False}),
                         two(CURVE_L))


if __name__ == "__main__":
    unittest.main()
