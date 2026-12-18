# SPDX-License-Identifier: MIT
"""What cools, named by the presets: each cooling's fan profile, and in a
dock's cooling the dock's profile (a fan and a pump curve together).

The rules under test:
- putting a preset in force puts its fan profile for the cooling in force,
  and in a dock's cooling its dock profile; none named, or a built-in, is
  the system's;
- the dock connecting or going moves the preset running to its profiles
  for the new cooling;
- the Fans and Cooling Dock pages only make and change profiles: saving
  the one in force writes it at once, nothing else does;
- a profile a preset names can't be deleted, and renaming one renames it
  in the presets that name it; a preset can't name one there isn't;
- what's in force matches a preset only if its profiles do too;
- a profile kept before presets named what cools is upgraded once, so the
  machine runs as it did.
"""

import unittest
from types import SimpleNamespace
from unittest import mock

from hydroc.fans import profiles as fp
from hydroc.fans.curves import as_lists
from hydroc.lpp import events as lpp_events
from hydroc.lpp import profiles as dp
from hydroc.lpp.curves import CurveError, check_fan
from hydroc.lpp.models import DockCurves
from hydroc.lpp.profile_service import DockProfiles
from hydroc.core.models import ProfileRefs
from hydroc.performance import cooling as pc
from hydroc.performance import presets
from tests.engine.test_fan_profiles import CALM, HUSH, two
from tests.engine.test_presets import ServerStub, mine
from vendors.models import Cooling

WATER = Cooling("water", "Water", "💧")
DOCK = SimpleNamespace(cooling=WATER, fan_range=(0, 100),
                       pump_modes=("off", "low", "medium", "high", "max"), pump_off="off")
FAN = {"points": [[30, 20], [70, 80]], "hysteresis_c": 3}
PUMP = {"points": [[30, "low"], [60, "max"]], "hysteresis_c": 3}
LOUD = {"points": [[30, 60], [60, 100]], "hysteresis_c": 3}
SYSTEM_SENT = {"op": "curves", "fan": None, "pump": None}


def sent(fan, pump) -> dict:
    return {"op": "curves", "fan": fan, "pump": pump}


def fans_and_dock() -> dict:
    """Hush on air, Calm in water; the dock's Cool and Loud; Cool, a preset
    naming Hush on air, Calm and the dock's Cool in water."""
    return {fp.KEY: {"air": {"Hush": two(HUSH)}, "water": {"Calm": two(CALM)}},
            dp.KEY: {"Cool": {"fan": FAN, "pump": PUMP}, "Loud": {"fan": LOUD, "pump": None}},
            presets.KEY: [mine(cooling={"air": {"fan_profile": "Hush"},
                                        "water": {"fan_profile": "Calm",
                                                  "dock_profile": "Cool"}})]}


class DockProfileList(unittest.TestCase):
    """hydroc.lpp.profiles: the dock's profiles, by name."""

    def test_the_systems_first_then_the_users(self):
        got = dp.profiles(DOCK, fans_and_dock())
        self.assertEqual([(p["name"], p["builtin"]) for p in got],
                         [("System", True), ("Cool", False), ("Loud", False)])
        self.assertEqual((got[0]["fan"], got[0]["pump"]), (None, None))
        self.assertEqual((got[1]["fan"], got[1]["pump"]), (FAN, PUMP))

    def test_one_that_no_longer_fits_isnt_offered(self):
        prof = {dp.KEY: {"Hot": {"fan": {"points": [[30, 150]]}, "pump": None},
                         "Stuck": {"fan": None, "pump": {"points": [[30, "off"]]}},
                         "Junk": 3, "Ok": {"fan": None, "pump": None}}}
        self.assertEqual([p["name"] for p in dp.profiles(DOCK, prof)], ["System", "Ok"])

    def test_curves_of(self):
        prof = fans_and_dock()
        self.assertEqual(dp.curves_of(DOCK, prof, None), DockCurves())
        self.assertEqual(dp.curves_of(DOCK, prof, "System"), DockCurves())
        self.assertEqual(dp.curves_of(DOCK, prof, "Loud"), DockCurves(check_fan(LOUD), None))
        self.assertIsNone(dp.curves_of(DOCK, prof, "Nope"))

    def test_save_checks_and_keeps_it_as_given(self):
        out, name = dp.save(DOCK, {}, " Cool ", [[30, 20], [70, 80]], None)
        self.assertEqual(name, "Cool")
        self.assertEqual(out[dp.KEY], {"Cool": {"fan": {"points": [[30, 20], [70, 80]],
                                                        "hysteresis_c": 3},
                                                "pump": None}})
        for name, fan, pump in (("system", FAN, None), ("", FAN, None), ("x" * 41, None, None),
                                ("A", {"points": [[30, 101]]}, None),
                                ("A", None, {"points": [[30, "low"], [40, "off"]]})):
            with self.subTest(name=name), self.assertRaises(CurveError):
                dp.save(DOCK, {}, name, fan, pump)
        with self.assertRaises(CurveError):
            dp.save(DOCK, fans_and_dock(), "cool", FAN, None, new=True)

    def test_rename_and_delete(self):
        prof = {**fans_and_dock(), dp.LAST_KEY: "Cool"}
        out, to = dp.rename(prof, "Cool", "Chill")
        self.assertEqual((to, list(out[dp.KEY]), out[dp.LAST_KEY]),
                         ("Chill", ["Chill", "Loud"], "Chill"))
        for name, to in (("System", "X"), ("Nope", "X"), ("Cool", "loud"), ("Cool", "System")):
            with self.subTest(name=name, to=to), self.assertRaises(CurveError):
                dp.rename(prof, name, to)
        self.assertEqual(list(dp.delete(prof, "Loud")[dp.KEY]), ["Cool"])
        with self.assertRaises(CurveError):
            dp.delete(prof, "System")


class DockProfileService(unittest.TestCase):
    """DockProfiles: kept, and sent to the dock's link."""

    def setUp(self):
        self.profile = fans_and_dock()
        self.send = mock.Mock(return_value={"ok": True})
        self.refs = ProfileRefs(mock.Mock(return_value=[]),
                                mock.Mock(side_effect=lambda p, old, new, c: p))
        self.adapter = DOCK
        self.svc = DockProfiles(adapter=lambda: self.adapter,
                                load=lambda: (dict(self.profile), None),
                                update=lambda change: self._save(change(dict(self.profile))),
                                send=self.send, refs=self.refs)

    def _save(self, prof):
        self.profile = dict(prof)

    def test_put_sends_it_and_keeps_it_in_force(self):
        self.assertTrue(self.svc.put("Cool"))
        self.send.assert_called_once_with(sent(FAN, PUMP))
        self.assertEqual(self.profile[dp.LAST_KEY], "Cool")
        self.assertEqual(self.svc.status()["in_force"], "Cool")
        self.assertTrue(self.svc.put(None))
        self.assertEqual(self.send.call_args.args[0], SYSTEM_SENT)
        self.assertNotIn(dp.LAST_KEY, self.profile)
        self.assertEqual(self.svc.status()["in_force"], "System")

    def test_one_that_isnt_there_is_the_systems(self):
        self.profile[dp.LAST_KEY] = "Cool"
        self.assertTrue(self.svc.put("Gone"))
        self.send.assert_called_once_with(SYSTEM_SENT)
        self.assertNotIn(dp.LAST_KEY, self.profile)

    def test_the_link_refusing_keeps_what_was_in_force(self):
        self.send.return_value = {"ok": False, "error": "no link"}
        self.assertFalse(self.svc.put("Cool"))
        self.assertNotIn(dp.LAST_KEY, self.profile)

    def test_saving_the_one_in_force_sends_it_others_dont(self):
        body, code = self.svc.edit("save", {"name": "Loud", "fan": FAN, "pump": None})
        self.assertEqual(code, 200, body)
        self.assertNotIn("live", body)
        self.send.assert_not_called()
        self.profile[dp.LAST_KEY] = "Loud"
        body, code = self.svc.edit("save", {"name": "Loud", "fan": LOUD, "pump": PUMP})
        self.assertEqual(code, 200, body)
        self.assertIs(body["live"], True)
        self.send.assert_called_once_with(sent(LOUD, PUMP))
        self.assertEqual(self.profile[dp.KEY]["Loud"], {"fan": LOUD, "pump": PUMP})

    def test_a_bad_curve_is_a_400_and_saves_nothing(self):
        was = dict(self.profile)
        body, code = self.svc.edit("save", {"name": "X", "fan": {"points": [[20, 50]]}})
        self.assertEqual((code, body["ok"]), (400, False))
        self.assertEqual(self.profile, was)

    def test_delete_refused_while_a_preset_names_it(self):
        self.refs.users.return_value = ["Cool"]
        body, code = self.svc.edit("delete", {"name": "Cool"})
        self.assertEqual(code, 400)
        self.assertIn("Cool", body["error"])
        self.assertIn("Cool", self.profile[dp.KEY])
        self.refs.users.assert_called_once_with(mock.ANY, "Cool", None)

    def test_rename_goes_through_the_presets(self):
        body, code = self.svc.edit("rename", {"name": "Cool", "to": "Chill"})
        self.assertEqual((code, body["name"]), (200, "Chill"))
        self.refs.renamed.assert_called_once_with(mock.ANY, "Cool", "Chill", None)

    def test_no_dock_nothing_to_do(self):
        self.adapter = None
        self.assertEqual(self.svc.status(), {"supported": False, "profiles": [],
                                             "in_force": None})
        self.assertEqual(self.svc.edit("save", {"name": "X"})[1], 400)
        self.assertFalse(self.svc.put("Cool"))
        self.send.assert_not_called()


class PresetsNameThem(unittest.TestCase):
    """hydroc.performance.cooling: what follows a profile through the presets."""

    def test_users_by_cooling_for_fans_any_dock_cooling_for_the_dock(self):
        prof = fans_and_dock()
        self.assertEqual(pc.users(prof, presets.FAN, "Hush", "air"), ["Cool"])
        self.assertEqual(pc.users(prof, presets.FAN, "Hush", "water"), [])
        self.assertEqual(pc.users(prof, presets.DOCK, "Cool"), ["Cool"])
        self.assertEqual(pc.users(prof, presets.DOCK, "Loud"), [])
        self.assertEqual(pc.users({}, presets.DOCK, "Cool"), [])

    def test_renamed_in_the_coolings_that_can_name_it(self):
        prof = fans_and_dock()
        prof[presets.KEY][0]["cooling"]["water"]["fan_profile"] = "Hush"
        out = pc.renamed(prof, presets.FAN, "Hush", "Soft", "air")
        blocks = out[presets.KEY][0]["cooling"]
        self.assertEqual((blocks["air"]["fan_profile"], blocks["water"]["fan_profile"]),
                         ("Soft", "Hush"))
        self.assertEqual(prof[presets.KEY][0]["cooling"]["air"]["fan_profile"], "Hush")
        out = pc.renamed(prof, presets.DOCK, "Cool", "Chill")
        self.assertEqual(out[presets.KEY][0]["cooling"]["water"]["dock_profile"], "Chill")
        self.assertNotIn(presets.KEY, pc.renamed({}, presets.DOCK, "Cool", "Chill"))


class Upgrade(unittest.TestCase):
    """cooling.upgrade: kept as before, the machine runs as it did."""

    def legacy(self) -> dict:
        return {fp.LEGACY_KEY: {"Hush": {"cooling": {"air": two(HUSH), "water": two(CALM)}}},
                fp.LEGACY_FOR_KEY: {"water": "Hush"},
                presets.KEY: [mine(cooling={"air": {}, "water": {"fan_profile": "Mine"}}),
                              mine(id="user-b", label="B", cooling={"air": {}})]}

    def test_the_chosen_fan_profile_is_the_presets_in_that_cooling(self):
        out = pc.upgrade(self.legacy(), ["air", "water"])
        self.assertNotIn(fp.LEGACY_KEY, out)
        self.assertNotIn(fp.LEGACY_FOR_KEY, out)
        self.assertEqual(out[fp.KEY]["water"]["Hush"], two(CALM))
        a, b = out[presets.KEY]
        self.assertEqual(a["cooling"], {"air": {}, "water": {"fan_profile": "Mine"}})
        self.assertEqual(b["cooling"], {"air": {}})       # no water settings, none named
        self.assertNotIn(dp.KEY, out)

    def test_the_docks_curves_become_a_profile_the_presets_name(self):
        now = DockCurves(check_fan(FAN), None)
        out = pc.upgrade(self.legacy(), ["air", "water"], adapter=DOCK, dock_now=now)
        self.assertEqual(out[dp.KEY], {pc.UPGRADED_DOCK: {"fan": FAN, "pump": None}})
        self.assertEqual(out[dp.LAST_KEY], pc.UPGRADED_DOCK)
        a, b = out[presets.KEY]
        self.assertEqual(a["cooling"]["water"], {"fan_profile": "Mine",
                                                 "dock_profile": pc.UPGRADED_DOCK})
        self.assertNotIn("dock_profile", a["cooling"]["air"])

    def test_the_systems_dock_or_profiles_already_nothing_more(self):
        prof = {dp.KEY: {}, presets.KEY: []}
        now = DockCurves(check_fan(FAN), None)
        self.assertIs(pc.upgrade(prof, ["air", "water"], adapter=DOCK, dock_now=now), prof)
        self.assertEqual(pc.upgrade({}, ["air", "water"], adapter=DOCK,
                                    dock_now=DockCurves()), {})


class Driven(ServerStub):
    """The daemon with a dock: presets put the fan and dock profiles in
    force; the pages only make and change them."""

    def setUp(self):
        p = mock.patch.object(lpp_events, "dock", return_value=DOCK)
        p.start()
        self.addCleanup(p.stop)
        super().setUp()
        self.now = "air"
        self.cooling = lambda: self.now
        self.kinds = lambda: [lpp_events.AIR, WATER]
        self.profile = fans_and_dock()
        p = mock.patch.object(self.d.dock, "call", return_value={"ok": True})
        self.link = p.start()
        self.addCleanup(p.stop)

    def curves(self):
        return {f: as_lists(pts) for f, pts in (self.m.curves or {}).items()}

    def sent(self) -> list[dict]:
        return [c.args[0] for c in self.link.call_args_list]

    def test_a_preset_puts_its_fan_profile_on_air_and_sends_no_dock(self):
        out = self.d.presets.apply("user-cool")
        self.assertTrue(out["ok"], out)
        self.assertEqual(self.curves(), two(HUSH))
        self.assertEqual((self.profile["fan_curve_system"], self.profile[fp.LAST_KEY]),
                         (False, "Hush"))
        self.assertEqual(self.sent(), [])
        self.assertEqual(out["applied"], "user-cool")

    def test_in_water_its_water_fan_profile_and_its_dock_profile(self):
        self.now = "water"
        out = self.d.presets.apply("user-cool")
        self.assertTrue(out["ok"], out)
        self.assertEqual(self.curves(), two(CALM))
        self.assertEqual(self.profile[fp.LAST_KEY], "Calm")
        self.assertEqual(self.sent(), [sent(FAN, PUMP)])
        self.assertEqual(self.profile[dp.LAST_KEY], "Cool")
        self.assertEqual(out["applied"], "user-cool")

    def test_a_builtin_hands_both_to_the_system(self):
        self.now = "water"
        self.d.presets.apply("user-cool")
        out = self.d.presets.apply("quiet")
        self.assertTrue(out["ok"], out)
        self.assertIn(("release curves",), self.m.log)
        self.assertIs(self.profile["fan_curve_system"], True)
        self.assertNotIn(fp.LAST_KEY, self.profile)
        self.assertEqual(self.sent()[-1], SYSTEM_SENT)
        self.assertNotIn(dp.LAST_KEY, self.profile)

    def test_a_profile_gone_is_the_systems(self):
        self.profile[presets.KEY] = [mine(cooling={"air": {"fan_profile": "Gone"}})]
        out = self.d.presets.apply("user-cool")
        self.assertTrue(out["ok"], out)
        self.assertIs(self.profile["fan_curve_system"], True)
        self.assertIsNone(self.m.curves)

    def test_the_dock_coming_and_going_moves_the_preset_with_it(self):
        self.d.presets.apply("user-cool")
        self.now = "water"
        self.d.presets.follow_cooling("air", "water")
        self.assertEqual(self.curves(), two(CALM))
        self.assertEqual(self.sent(), [sent(FAN, PUMP)])
        self.now = "air"
        self.d.presets.follow_cooling("water", "air")
        self.assertEqual(self.curves(), two(HUSH))
        self.assertEqual(len(self.sent()), 1)          # the dock's gone: nothing to send

    def test_what_matches_counts_the_profiles(self):
        out = self.d.presets.apply("user-cool")
        self.assertEqual(out["applied"], "user-cool")
        prof, _ = self.d.load()
        self.assertEqual(presets.match(self.m, prof, {}, "air"), "user-cool")
        prof[fp.LAST_KEY] = "quiet"
        self.assertEqual(presets.match(self.m, prof, {}, "air"), presets.CUSTOM)
        prof = {**self.profile, dp.LAST_KEY: "Loud"}
        self.now = "water"
        self.d.presets.apply("user-cool")
        prof, _ = self.d.load()
        self.assertEqual(presets.match(self.m, prof, {}, "water"), "user-cool")
        prof[dp.LAST_KEY] = "Loud"
        self.assertEqual(presets.match(self.m, prof, {}, "water"), presets.CUSTOM)

    # -- the pages: make and change, the one in force live --------------------

    def test_saving_the_fan_profile_in_force_writes_it(self):
        self.d.presets.apply("user-cool")
        body, code = self.d.fans.edit("save", {"name": "Hush", "curves": two(CALM)})
        self.assertEqual(code, 200, body)
        self.assertIs(body["live"], True)
        self.assertEqual(self.curves(), two(CALM))
        self.assertEqual(self.profile["fan_curve_cpu"], CALM)
        self.assertEqual(body["active_profile"], "Hush")

    def test_saving_one_not_in_force_writes_nothing(self):
        self.d.presets.apply("user-cool")
        writes = len(self.m.log)
        for payload in ({"name": "Other", "curves": two(CALM)},
                        {"name": "Calm", "cooling": "water", "curves": two(HUSH)}):
            body, code = self.d.fans.edit("save", payload)
            self.assertEqual(code, 200, body)
            self.assertNotIn("live", body)
        self.assertEqual(len(self.m.log), writes)
        self.assertEqual(self.profile[fp.KEY]["water"]["Calm"], two(HUSH))
        self.assertEqual(self.profile[fp.KEY]["air"]["Hush"], two(HUSH))
        self.assertEqual(body["cooling_edited"], "water")

    def test_saving_the_dock_profile_in_force_sends_it(self):
        self.now = "water"
        self.d.presets.apply("user-cool")
        body, code = self.d.dock_profiles.edit("save", {"name": "Cool", "fan": LOUD,
                                                        "pump": PUMP})
        self.assertEqual(code, 200, body)
        self.assertIs(body["live"], True)
        self.assertEqual(self.sent()[-1], sent(LOUD, PUMP))

    def test_a_fan_profile_a_preset_names_cant_be_deleted(self):
        body, code = self.d.fans.edit("delete", {"name": "Hush"})
        self.assertEqual(code, 400)
        self.assertIn("Cool", body["error"])
        self.assertIn("Hush", self.profile[fp.KEY]["air"])
        self.profile[fp.KEY]["water"]["Hush"] = two(HUSH)        # the same name in water
        body, code = self.d.fans.edit("delete", {"name": "Hush", "cooling": "water"})
        self.assertEqual(code, 200, body)
        self.assertNotIn("Hush", self.profile[fp.KEY]["water"])

    def test_a_dock_profile_a_preset_names_cant_be_deleted(self):
        body, code = self.d.dock_profiles.edit("delete", {"name": "Cool"})
        self.assertEqual(code, 400)
        self.assertIn("Cool", self.profile[dp.KEY])
        self.assertEqual(self.d.dock_profiles.edit("delete", {"name": "Loud"})[1], 200)

    def test_renaming_renames_it_in_the_presets(self):
        body, code = self.d.fans.edit("rename", {"name": "Hush", "to": "Soft"})
        self.assertEqual(code, 200, body)
        body, code = self.d.dock_profiles.edit("rename", {"name": "Cool", "to": "Chill"})
        self.assertEqual(code, 200, body)
        blocks = self.profile[presets.KEY][0]["cooling"]
        self.assertEqual(blocks["air"]["fan_profile"], "Soft")
        self.assertEqual(blocks["water"], {"fan_profile": "Calm", "dock_profile": "Chill"})

    def test_a_preset_cant_name_a_profile_there_isnt(self):
        for payload in ({"name": "X", "base": "quiet", "cooling": "air", "fan_profile": "Calm"},
                        {"name": "X", "base": "quiet", "cooling": "water",
                         "dock_profile": "Gone"}):
            with self.subTest(payload=payload):
                body, code = self.d.presets.edit("save", payload)
                self.assertEqual(code, 400, body)
        body, code = self.d.presets.edit("save", {"name": "X", "base": "quiet",
                                                  "cooling": "water", "fan_profile": "Calm",
                                                  "dock_profile": "Loud"})
        self.assertEqual(code, 200, body)
        x = next(r for r in self.profile[presets.KEY] if r["label"] == "X")
        self.assertEqual(x["cooling"]["water"], {"fan_profile": "Calm", "dock_profile": "Loud"})

    def test_the_presets_say_what_they_name(self):
        body = self.d.presets.listing()
        got = next(p for p in body["presets"] if p["id"] == "user-cool")
        self.assertEqual(got["fan_profile"], "Hush")
        self.assertEqual((got["cooling"]["water"]["fan_profile"],
                          got["cooling"]["water"]["dock_profile"]), ("Calm", "Cool"))
        self.assertIn("dock: Cool", got["cooling"]["water"]["desc"])

    # -- the upgrade, once at start --------------------------------------------

    def test_the_daemon_upgrades_the_profile_once(self):
        self.profile = Upgrade().legacy()
        now = DockCurves(check_fan(FAN), None)
        with mock.patch("hydroc.server.daemon.saved_curves", return_value=now):
            self.d._upgrade()
            upgraded = self.profile
            self.d._upgrade()
        self.assertIs(self.profile, upgraded, "saved again with nothing to upgrade")
        self.assertNotIn(fp.LEGACY_KEY, self.profile)
        self.assertEqual(self.profile[dp.LAST_KEY], pc.UPGRADED_DOCK)
        self.assertEqual(self.profile[fp.KEY]["air"]["Hush"], two(HUSH))


if __name__ == "__main__":
    unittest.main()
