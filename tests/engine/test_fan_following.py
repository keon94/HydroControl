# SPDX-License-Identifier: MIT
"""The server's fan profiles with a dock: put in force by their curves for
the cooling in force, and moved to the new cooling's when the dock comes
or goes (server.follow_cooling, on the cooling event)."""

from unittest import mock

from hydroc import server
from hydroc.lpp import events as lpp_events
from hydroc.performance import fanprofiles as fp
from hydroc.performance.fans import as_lists
from tests.engine.test_fan_profiles import CALM, CURVE_L, HUSH, two
from tests.engine.test_presets import ServerStub
from vendors.models import Cooling


class FanFollowing(ServerStub):

    def setUp(self):
        super().setUp()
        water = Cooling("water", "Water", "💧")
        self.watch = lpp_events.cooling
        was = self.watch.state
        self.addCleanup(setattr, self.watch, "state", was)
        self.watch.state = "air"
        p = mock.patch.object(server, "coolings", lambda: [lpp_events.AIR, water])
        p.start()
        self.addCleanup(p.stop)
        self.profile = {fp.KEY: {"Hush": {"cooling": {"air": two(HUSH),
                                                      "water": two(CALM)}}}}

    def curves(self):
        return {f: as_lists(pts) for f, pts in (self.m.curves or {}).items()}

    def test_apply_puts_the_curves_for_the_cooling_in_force(self):
        body, code = server.apply_fan_profile("Hush")
        self.assertEqual(code, 200, body)
        self.assertTrue(body["ok"], body)
        self.assertEqual(self.curves(), two(HUSH))
        self.assertEqual((self.profile["fan_curve_system"], self.profile[fp.LAST_KEY]),
                         (False, "Hush"))
        self.assertEqual((body["active_profile"], body["cooling"]["now"]), ("Hush", "air"))

    def test_an_unknown_profile(self):
        body, code = server.apply_fan_profile("Nope")
        self.assertEqual((code, body["ok"]), (400, False))

    def test_the_dock_coming_moves_the_fans_to_its_curves(self):
        server.apply_fan_profile("Hush")
        self.watch.state = "water"
        server.follow_cooling("air", "water")
        self.assertEqual(self.curves(), two(CALM))
        self.assertEqual(self.profile["fan_curve_cpu"], CALM)
        self.watch.state = "air"
        server.follow_cooling("water", "air")
        self.assertEqual(self.curves(), two(HUSH))

    def test_curves_of_no_profile_stay(self):
        mixed = {"cpu": CALM, "gpu": HUSH}
        self.profile.update(fan_curve_system=False, fan_curve_cpu=CALM, fan_curve_gpu=HUSH)
        self.watch.state = "water"
        server.follow_cooling("air", "water")
        # The built-in preset following puts the profile's own curves back.
        self.assertIn(self.curves(), ({}, mixed))
        self.assertEqual((self.profile["fan_curve_cpu"], self.profile["fan_curve_gpu"]),
                         (CALM, HUSH))

    def test_the_systems_fans_stay(self):
        self.watch.state = "water"
        server.follow_cooling("air", "water")
        self.assertIsNone(self.m.curves)

    def test_at_start_docked_with_the_air_curves_left(self):
        server.apply_fan_profile("Hush")
        self.watch.state = "water"
        server.follow_cooling(None, "water")
        self.assertEqual(self.curves(), two(CALM))

    def test_saving_on_the_dock_changes_its_curves_only(self):
        self.watch.state = "water"
        body, code = server.edit_fan_profiles("save", {"name": "Hush", "curves": two(CURVE_L)})
        self.assertEqual(code, 200, body)
        self.assertEqual(self.profile[fp.KEY]["Hush"]["cooling"],
                         {"air": two(HUSH), "water": two(CURVE_L)})
        self.assertEqual(self.profile[fp.LAST_KEY], "Hush")
        hush = next(p for p in body["profiles"] if p["name"] == "Hush")
        self.assertEqual(hush["curves"], two(CURVE_L))

    def test_renaming_through_the_server(self):
        body, code = server.edit_fan_profiles("rename", {"name": "Hush", "to": "Soft"})
        self.assertEqual(code, 200, body)
        self.assertEqual(body["name"], "Soft")
        self.assertIn("Soft", self.profile[fp.KEY])
        body, code = server.edit_fan_profiles("rename", {"name": "Nope", "to": "X"})
        self.assertEqual(code, 400)

    def test_saving_for_the_other_cooling(self):
        body, code = server.edit_fan_profiles("save", {"name": "Hush", "cooling": "water",
                                                       "curves": two(CURVE_L)})
        self.assertEqual(code, 200, body)
        self.assertEqual(self.profile[fp.KEY]["Hush"]["cooling"]["air"], two(HUSH))
        self.assertNotIn(fp.LAST_KEY, self.profile)        # not the cooling in force
        body, code = server.edit_fan_profiles("save", {"name": "Hush", "cooling": "ice",
                                                       "curves": two(CURVE_L)})
        self.assertEqual(code, 400)
