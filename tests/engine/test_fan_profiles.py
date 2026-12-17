# SPDX-License-Identifier: MIT
"""Named fan profiles: the machine's curves and the user's, by name, with
the user's curves for each cooling.

The rules under test:
- the machine's come first, are the same in every cooling, and can't be
  overwritten or deleted;
- the user's are checked against the machine's limits on the way in, and
  again on the way out: one that no longer fits isn't offered;
- a new one takes its curves in every cooling, and saving one again
  changes them in one cooling only;
- the profile in force is the one whose curves in the cooling in force are
  in force, and none while the fans are the system's;
- the cooling changing puts in force the profile chosen for the new
  cooling, else moves the profile running to its curves there.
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
    """Hush: HUSH on air, CALM in water."""
    return {fp.KEY: {"Hush": {"cooling": {"air": two(HUSH), "water": two(CALM)}}}}


class Profiles(unittest.TestCase):

    def test_the_machines_then_the_users(self):
        got = fp.profiles(SPEC, hush_calm(), "water", BOTH)
        self.assertEqual([(p["name"], p["builtin"]) for p in got],
                         [("quiet", True), ("Hush", False)])
        self.assertEqual(got[0]["cooling"], {"air": two(CURVE_L), "water": two(CURVE_L)})
        self.assertEqual(got[1]["curves"], two(CALM))
        self.assertEqual(got[1]["cooling"], {"air": two(HUSH), "water": two(CALM)})

    def test_one_saved_before_coolings_is_the_same_in_all(self):
        prof = {fp.KEY: {"Hush": two(HUSH)}}
        got = fp.profiles(SPEC, prof, "water", BOTH)[1]
        self.assertEqual(got["cooling"], {"air": two(HUSH), "water": two(HUSH)})

    def test_no_curves_for_a_cooling_is_its_air_ones(self):
        prof = {fp.KEY: {"Hush": {"cooling": {"air": two(HUSH)}}}}
        self.assertEqual(fp.curves_of(SPEC, prof, "Hush", "water"), two(HUSH))

    def test_one_that_no_longer_fits_isnt_offered(self):
        prof = {fp.KEY: {"Bad": {"cpu": [[0, 0, 0]], "gpu": HUSH},
                         "Half": {"cpu": HUSH},
                         "WetBad": {"cooling": {"air": two(HUSH), "water": {"cpu": HUSH}}},
                         "Junk": 3}}
        self.assertEqual([p["name"] for p in fp.profiles(SPEC, prof)], ["quiet"])


class Save(unittest.TestCase):

    def test_a_new_one_takes_its_curves_in_every_cooling(self):
        prof = {"x": 1}
        out, name = fp.save(SPEC, prof, " Hush ", two(HUSH), cooling="air", coolings=BOTH)
        self.assertEqual(name, "Hush")
        self.assertEqual(prof, {"x": 1})
        self.assertEqual(out[fp.KEY], {"Hush": {"cooling": {"air": two(HUSH),
                                                            "water": two(HUSH)}}})

    def test_again_changes_one_cooling(self):
        out, _ = fp.save(SPEC, {}, "Hush", two(HUSH), cooling="air", coolings=BOTH)
        out, _ = fp.save(SPEC, out, "hush", two(CALM), cooling="water", coolings=BOTH)
        self.assertEqual(out[fp.KEY], {"hush": {"cooling": {"air": two(HUSH),
                                                            "water": two(CALM)}}})

    def test_no_cooling_named_is_every_one(self):
        out, _ = fp.save(SPEC, hush_calm(), "Hush", two(CURVE_L), cooling=None, coolings=BOTH)
        self.assertEqual(fp.profiles(SPEC, out, "air", BOTH)[1]["cooling"],
                         {"air": two(CURVE_L), "water": two(CURVE_L)})

    def test_one_saved_before_coolings_keeps_its_curves_elsewhere(self):
        out, _ = fp.save(SPEC, {fp.KEY: {"Hush": two(HUSH)}}, "Hush", two(CALM),
                      cooling="water", coolings=BOTH)
        self.assertEqual(out[fp.KEY]["Hush"], {"cooling": {"air": two(HUSH),
                                                           "water": two(CALM)}})

    def test_refusals(self):
        good = two(HUSH)
        for name, curves in (("Quiet", good), ("", good), ("x" * 41, good),
                             ("A", {"cpu": HUSH}), ("A", {"cpu": HUSH, "gpu": [[0, 0, 0]]}),
                             ("A", {"cpu": HUSH, "gpu": [[0, 0, 0], [50, 60, 30], [90, 80, 100]]})):
            with self.subTest(name=name), self.assertRaises(CurveError):
                fp.save(SPEC, {}, name, curves, cooling="air", coolings=BOTH)
        with self.assertRaises(CurveError):
            fp.delete({}, "quiet")

    def test_delete_forgets_it_as_the_last(self):
        prof = {**hush_calm(), fp.LAST_KEY: "Hush"}
        out = fp.delete(prof, "Hush")
        self.assertEqual(out[fp.KEY], {})
        self.assertNotIn(fp.LAST_KEY, out)


class InForce(unittest.TestCase):

    def test_by_its_curves_in_the_cooling(self):
        prof = hush_calm()
        self.assertEqual(fp.active(SPEC, prof, two(HUSH), "air"), "Hush")
        self.assertEqual(fp.active(SPEC, prof, two(CALM), "water"), "Hush")
        self.assertIsNone(fp.active(SPEC, prof, two(CALM), "air"))
        self.assertEqual(fp.active(SPEC, prof, two(CURVE_L), "water"), "quiet")
        self.assertIsNone(fp.active(SPEC, prof, {"cpu": HUSH, "gpu": CURVE_L}, "air"))

    def test_two_alike_is_the_one_last_put_in_force(self):
        """Mine: the machine's quiet on air, its own in water."""
        prof = {fp.KEY: {"Mine": {"cooling": {"air": two(CURVE_L), "water": two(CALM)}}}}
        self.assertEqual(fp.active(SPEC, prof, two(CURVE_L), "air"), "quiet")
        prof[fp.LAST_KEY] = "Mine"
        self.assertEqual(fp.active(SPEC, prof, two(CURVE_L), "air"), "Mine")


class Follow(unittest.TestCase):

    def follow(self, prof, in_force, was, now="water"):
        return fp.to_follow(SPEC, prof, in_force, was=was, now=now, coolings=BOTH)

    def test_the_one_running_moves_to_its_curves_there(self):
        self.assertEqual(self.follow(hush_calm(), two(HUSH), "air"), "Hush")
        self.assertEqual(self.follow(hush_calm(), two(CALM), "water", now="air"), "Hush")

    def test_nothing_when_its_curves_are_the_same_there(self):
        self.assertIsNone(self.follow(hush_calm(), two(CURVE_L), "air"))

    def test_curves_of_no_profile_are_left(self):
        self.assertIsNone(self.follow(hush_calm(), two(CALM), "air"))

    def test_the_systems_fans_are_left(self):
        self.assertIsNone(self.follow(hush_calm(), None, "air"))

    def test_at_start_only_one_left_on_another_coolings_curves(self):
        """Docked while the service was down: Hush's air curves in force."""
        self.assertEqual(self.follow(hush_calm(), two(HUSH), None), "Hush")
        self.assertIsNone(self.follow(hush_calm(), two(CALM), None))
        self.assertIsNone(self.follow(hush_calm(), two(HUSH), None, now="air"))

    def test_the_last_put_in_force_decides_between_two(self):
        prof = {fp.KEY: {"Mine": {"cooling": {"air": two(CURVE_L), "water": two(CALM)}}}}
        self.assertIsNone(self.follow(prof, two(CURVE_L), "air"))   # quiet, the same
        prof[fp.LAST_KEY] = "Mine"
        self.assertEqual(self.follow(prof, two(CURVE_L), "air"), "Mine")


class Chosen(unittest.TestCase):
    """A profile chosen for each cooling, put in force on going into it."""

    def follow(self, prof, in_force, was="water", now="air"):
        return fp.to_follow(SPEC, prof, in_force, was=was, now=now, coolings=BOTH)

    def with_calm(self) -> dict:
        prof = hush_calm()
        prof[fp.KEY]["Calm"] = {"cooling": {"air": two(HUSH[:3] + [[90, 85, 100]]),
                                            "water": two(HUSH)}}
        return prof

    def test_the_one_chosen_for_the_cooling_goes_in_force(self):
        prof = fp.choose(SPEC, self.with_calm(), "Calm", "air")
        # Hush runs on water; on air, Calm.
        self.assertEqual(self.follow(prof, two(CALM)), "Calm")

    def test_nothing_when_its_curves_are_in_force_already(self):
        prof = fp.choose(SPEC, self.with_calm(), "Hush", "air")
        self.assertIsNone(self.follow(prof, two(HUSH)))

    def test_even_curves_of_no_profile_give_way_to_it(self):
        prof = fp.choose(SPEC, self.with_calm(), "quiet", "air")
        self.assertEqual(self.follow(prof, two(HUSH[:2] + [[70, 65, 61], [85, 80, 100]])),
                         "quiet")

    def test_the_systems_fans_are_left(self):
        prof = fp.choose(SPEC, self.with_calm(), "Calm", "air")
        self.assertIsNone(self.follow(prof, None))

    def test_none_chosen_the_one_running_follows(self):
        self.assertEqual(self.follow(self.with_calm(), two(CALM)), "Hush")

    def test_only_a_profile_can_be_chosen(self):
        with self.assertRaises(CurveError):
            fp.choose(SPEC, hush_calm(), "Nope", "air")

    def test_deleting_one_unchooses_it(self):
        prof = fp.delete(fp.choose(SPEC, self.with_calm(), "Calm", "air"), "Calm")
        self.assertEqual(prof[fp.FOR_KEY], {})
        self.assertIsNone(fp.chosen(SPEC, prof, "air"))

    def test_renaming_keeps_it_chosen_last_and_in_its_place(self):
        prof = fp.choose(SPEC, self.with_calm(), "Calm", "water")
        prof[fp.LAST_KEY] = "Calm"
        prof, to = fp.rename(SPEC, prof, "Calm", "  Still   air ")
        self.assertEqual(to, "Still air")
        self.assertEqual(list(prof[fp.KEY]), ["Hush", "Still air"])
        self.assertEqual(prof[fp.FOR_KEY], {"water": "Still air"})
        self.assertEqual(prof[fp.LAST_KEY], "Still air")
        self.assertEqual(fp.curves_of(SPEC, prof, "Still air", "water"), two(HUSH))

    def test_renaming_refuses_the_machines_a_taken_name_and_not_mine(self):
        for name, to in (("quiet", "Mine"), ("Calm", "hush"), ("Calm", "Quiet"),
                         ("Calm", " ")):
            with self.assertRaises(CurveError):
                fp.rename(SPEC, self.with_calm(), name, to)
        prof, _ = fp.rename(SPEC, self.with_calm(), "Calm", "CALM")    # its own case
        self.assertIn("CALM", prof[fp.KEY])

    def test_new_refuses_a_name_taken(self):
        with self.assertRaises(CurveError):
            fp.save(SPEC, hush_calm(), "hush", two(CALM), cooling="air",
                    coolings=BOTH, new=True)
        prof, name = fp.save(SPEC, hush_calm(), "Hush", two(CALM), cooling="air",
                             coolings=BOTH)
        self.assertEqual(fp.curves_of(SPEC, prof, name, "air"), two(CALM))


class Status(unittest.TestCase):

    def test_fan_status_lists_them_and_names_the_one_in_force(self):
        m = StubPower()
        prof = {"fan_curve_system": False, "fan_curve_cpu": CALM, "fan_curve_gpu": CALM,
                **hush_calm()}
        out = fanstatus.fan_status(m, prof, {}, cooling="water", coolings=BOTH)
        self.assertEqual([p["name"] for p in out["profiles"]], ["quiet", "Hush"])
        self.assertEqual(out["active_profile"], "Hush")
        self.assertIsNone(fanstatus.fan_status(m, prof, {}, cooling="air")["active_profile"])

    def test_none_in_force_while_the_fans_are_the_systems(self):
        prof = {"fan_curve_cpu": CURVE_L, "fan_curve_gpu": CURVE_L}
        self.assertIsNone(fanstatus.fan_status(StubPower(), prof, {})["active_profile"])
        self.assertIsNone(fanstatus.fan_intent(SPEC, prof))
        self.assertEqual(fanstatus.fan_intent(SPEC, {**prof, "fan_curve_system": False}),
                         two(CURVE_L))


if __name__ == "__main__":
    unittest.main()
