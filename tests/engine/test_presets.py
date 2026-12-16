# SPDX-License-Identifier: MIT
"""Presets: the machine's own modes, and the user's presets derived from them.

The rules under test:
- the built-in presets are the machine's modes, in their order, and leave
  CPU and GPU power to the system;
- a user preset is a mode plus, optionally, CPU and GPU power the machine
  takes; one that no longer fits the machine isn't offered;
- putting a preset in force hands what it leaves to the system back to it,
  and never touches the fans;
- what's in force is named by the preset it matches, else Custom;
- names are the user's, unique, and the machine's can't be changed;
- each mode is a category, its built-in and the user's made from it, with
  one active (not necessarily applied); the button walks the categories,
  putting each one's active preset in force.
"""

import unittest
from unittest import mock

from hydroc import server
from hydroc.core import hardware, machine
from hydroc.core.hardware import Hardware
from hydroc.performance import presets
from tests.engine.stub_machine import CURVE, NoModes, StubMachine, StubPower, detected

CPU = {"sustained": 90, "short": 110}
CURVE_L = [list(p) for p in CURVE]


def mine(**over) -> dict:
    return {"id": "user-cool", "label": "Cool", "base": "quiet", **over}


class Base(unittest.TestCase):

    def setUp(self):
        self.addCleanup(machine.pin, machine.UNIDENTIFIED)
        self.m = StubPower()
        machine.pin(detected(self.m))


class Builtin(Base):

    def test_one_per_mode_in_order(self):
        got = presets.available(self.m, {})
        self.assertEqual([p.id for p in got], ["fast", "even", "quiet"])
        self.assertTrue(all(p.builtin for p in got))
        self.assertEqual(got[0].label, "Fast")

    def test_each_is_named_with_its_modes_icon(self):
        got = {d["id"]: d for d in presets.describe(self.m, {presets.KEY: [mine()]})}
        self.assertEqual(got["fast"]["name"], "⚡ Fast")
        self.assertEqual((got["fast"]["label"], got["fast"]["icon"]), ("Fast", "⚡"))
        self.assertEqual(got["even"]["name"], "Even")        # a mode without one
        self.assertEqual(got["user-cool"]["name"], got["user-cool"]["label"])

    def test_the_icon_isnt_part_of_the_name_a_preset_may_not_take(self):
        with self.assertRaises(presets.PresetError):
            presets.save(self.m, {}, "fast", "even", None, None)

    def test_they_leave_power_to_the_system(self):
        p = presets.find(self.m, {}, "fast")
        self.assertEqual(presets.settings_for(self.m, p),
                         {"native_mode": "fast", "cpu_power_system": True,
                          "gpu_power_system": True})

    def test_a_group_the_machine_lacks_isnt_mentioned(self):
        m = StubMachine()
        self.assertEqual(presets.settings_for(m, presets.find(m, {}, "even")),
                         {"native_mode": "even"})

    def test_none_without_modes(self):
        self.assertEqual(presets.available(NoModes(), {}), [])
        self.assertEqual(presets.available(None, {}), [])
        self.assertIsNone(presets.next_in_cycle(NoModes(), {}, None))


class Mine(Base):

    def test_listed_after_the_machines(self):
        prof = {presets.KEY: [mine(cpu_power_w=CPU, gpu_ctgp_offset=10)]}
        got = presets.available(self.m, prof)
        self.assertEqual([p.id for p in got][-1], "user-cool")
        p = got[-1]
        self.assertFalse(p.builtin)
        self.assertEqual(presets.settings_for(self.m, p),
                         {"native_mode": "quiet", "cpu_power_system": False,
                          "cpu_power_w": CPU, "gpu_power_system": False,
                          "gpu_ctgp_offset": 10})

    def test_one_that_doesnt_fit_is_not_offered(self):
        bad = [mine(base="turbo"), mine(id="user-a", label="A", gpu_ctgp_offset=99),
               mine(id="user-b", label="B", cpu_power_w={"sustained": 90}),
               "junk", mine(id="user-c", label="C")]
        got = [p.id for p in presets.user(self.m, {presets.KEY: bad})]
        self.assertEqual(got, ["user-c"])

    def test_the_summary_says_what_it_sets(self):
        p = presets.user(self.m, {presets.KEY: [mine(cpu_power_w=CPU)]})[0]
        self.assertEqual(presets.summary(self.m, p),
                         "Quiet mode, CPU 90 / 110 W, GPU: system")


class Saving(Base):

    def test_save_adds_with_an_id_from_the_name(self):
        prof, p = presets.save(self.m, {}, "  My  Game ", "fast", CPU, 5)
        self.assertEqual(p.id, "user-my-game")
        self.assertEqual(p.label, "My Game")
        self.assertEqual(prof[presets.KEY], [{"id": "user-my-game", "label": "My Game",
                                              "base": "fast", "cpu_power_w": CPU,
                                              "gpu_ctgp_offset": 5}])

    def test_the_profile_given_is_not_changed(self):
        prof = {"x": 1}
        presets.save(self.m, prof, "A", "fast")
        self.assertEqual(prof, {"x": 1})

    def test_ids_stay_unique(self):
        prof, a = presets.save(self.m, {}, "A!", "fast")
        prof, b = presets.save(self.m, prof, "A?", "fast")
        self.assertNotEqual(a.id, b.id)

    def test_names_are_unique_including_the_machines(self):
        prof, _ = presets.save(self.m, {}, "Cool", "fast")
        for name in ("cool", "FAST"):
            with self.assertRaises(presets.PresetError):
                presets.save(self.m, prof, name, "even")

    def test_resaving_under_its_own_name_replaces_it(self):
        prof, p = presets.save(self.m, {}, "Cool", "fast")
        prof, q = presets.save(self.m, prof, "Cool", "fast", None, 9, pid=p.id)
        self.assertEqual(q.id, p.id)
        self.assertEqual([r.get("gpu_ctgp_offset") for r in prof[presets.KEY]], [9])

    def test_it_stays_in_its_category(self):
        prof, p = presets.save(self.m, {}, "Cool", "fast")
        with self.assertRaisesRegex(presets.PresetError, "Fast preset"):
            presets.save(self.m, prof, "Cool", "quiet", pid=p.id)

    def test_what_the_machine_doesnt_take_is_refused(self):
        for args in (("", "fast"), ("x" * 41, "fast"), ("A", "turbo"),
                     ("A", "fast", {"sustained": 500, "short": 110}),
                     ("A", "fast", {"sustained": 90}),
                     ("A", "fast", None, 99), ("A", "fast", None, "lots")):
            with self.subTest(args=args), self.assertRaises(presets.PresetError):
                presets.save(self.m, {}, *args)

    def test_a_machine_without_cpu_power_refuses_cpu_watts(self):
        with self.assertRaises(presets.PresetError):
            presets.save(StubMachine(), {}, "A", "fast", CPU)

    def test_the_machines_own_cant_be_changed(self):
        with self.assertRaises(presets.PresetError):
            presets.save(self.m, {}, "A", "fast", pid="fast")
        with self.assertRaises(presets.PresetError):
            presets.rename(self.m, {}, "fast", "Speedy")
        with self.assertRaises(presets.PresetError):
            presets.delete({}, "fast")

    def test_rename(self):
        prof = presets.rename(self.m, {presets.KEY: [mine()]}, "user-cool", "Chill")
        self.assertEqual(prof[presets.KEY][0]["label"], "Chill")
        self.assertEqual(prof[presets.KEY][0]["id"], "user-cool")
        with self.assertRaises(presets.PresetError):
            presets.rename(self.m, prof, "user-cool", "Even")

    def test_delete_forgets_it_as_the_last_picked(self):
        prof = presets.delete({presets.KEY: [mine()], presets.LAST_KEY: "user-cool"},
                              "user-cool")
        self.assertEqual(prof[presets.KEY], [])
        self.assertNotIn(presets.LAST_KEY, prof)


class Matching(Base):

    def test_a_mode_alone_is_its_builtin(self):
        self.assertEqual(presets.match(self.m, {}, {"native_mode": "quiet"}), "quiet")

    def test_power_of_the_users_is_custom_unless_a_preset_has_it(self):
        prof = {"cpu_power_system": False, "cpu_power_w": CPU}
        self.assertEqual(presets.match(self.m, prof, {"native_mode": "quiet"}),
                         presets.CUSTOM)
        prof[presets.KEY] = [mine(cpu_power_w=CPU)]
        self.assertEqual(presets.match(self.m, prof, {"native_mode": "quiet"}),
                         "user-cool")

    def test_power_left_to_the_system_doesnt_count(self):
        prof = {"cpu_power_system": True, "cpu_power_w": CPU}
        self.assertEqual(presets.match(self.m, prof, {"native_mode": "even"}), "even")

    def test_alike_presets_prefer_the_one_last_picked(self):
        prof = {presets.KEY: [mine()]}
        self.assertEqual(presets.match(self.m, prof, {"native_mode": "quiet"}), "quiet")
        prof[presets.LAST_KEY] = "user-cool"
        self.assertEqual(presets.match(self.m, prof, {"native_mode": "quiet"}),
                         "user-cool")

    def test_no_mode_is_custom(self):
        self.assertEqual(presets.match(self.m, {}, {}), presets.CUSTOM)

    def test_the_cycle_walks_the_modes(self):
        prof = {presets.KEY: [mine()]}
        nxt = lambda mode: presets.next_in_cycle(self.m, prof, mode)
        self.assertEqual(nxt("fast"), "even")
        self.assertEqual(nxt("even"), "quiet")
        self.assertEqual(nxt("quiet"), "fast")
        self.assertEqual(nxt(None), "fast")

    def test_reaching_a_mode_it_takes_that_ones_active_preset(self):
        prof = {presets.KEY: [mine()], presets.ACTIVE_KEY: {"quiet": "user-cool"}}
        self.assertEqual(presets.next_in_cycle(self.m, prof, "even"), "user-cool")


class Categories(Base):

    def setUp(self):
        super().setUp()
        self.prof = {presets.KEY: [mine(), mine(id="user-hot", label="Hot", base="fast"),
                                   mine(id="user-cold", label="Cold")]}

    def test_listed_by_mode_each_built_in_first(self):
        self.assertEqual([p.id for p in presets.available(self.m, self.prof)],
                         ["fast", "user-hot", "even", "quiet", "user-cool", "user-cold"])

    def test_the_built_in_is_active_until_another_is_chosen(self):
        self.assertEqual(presets.active_in(self.m, self.prof, "quiet").id, "quiet")
        prof = presets.activate(self.prof, presets.find(self.m, self.prof, "user-cold"))
        self.assertEqual(presets.active_in(self.m, prof, "quiet").id, "user-cold")
        self.assertEqual(presets.active_in(self.m, prof, "fast").id, "fast")

    def test_one_active_per_mode(self):
        prof = self.prof
        for pid in ("user-cool", "user-hot", "user-cold"):
            prof = presets.activate(prof, presets.find(self.m, prof, pid))
        self.assertEqual(prof[presets.ACTIVE_KEY], {"quiet": "user-cold", "fast": "user-hot"})
        act = [d["id"] for d in presets.describe(self.m, prof) if d["active"]]
        self.assertEqual(act, ["user-hot", "even", "user-cold"])

    def test_choosing_the_built_in_again_says_nothing(self):
        prof = presets.activate(self.prof, presets.find(self.m, self.prof, "user-cool"))
        prof = presets.activate(prof, presets.find(self.m, prof, "quiet"))
        self.assertNotIn(presets.ACTIVE_KEY, prof)

    def test_deleting_the_active_one_falls_back_to_the_built_in(self):
        prof = presets.activate(self.prof, presets.find(self.m, self.prof, "user-cool"))
        prof = presets.delete(prof, "user-cool")
        self.assertEqual(presets.active_in(self.m, prof, "quiet").id, "quiet")
        self.assertNotIn(presets.ACTIVE_KEY, prof)

    def test_a_preset_gone_from_the_profile_is_active_no_longer(self):
        prof = {presets.ACTIVE_KEY: {"quiet": "user-gone"}}
        self.assertEqual(presets.active_in(self.m, prof, "quiet").id, "quiet")

    def test_the_users_take_their_modes_icon(self):
        p = presets.find(self.m, self.prof, "user-hot")
        self.assertEqual(p.name, "⚡ Hot")


class Applying(Base):
    """server.apply_preset against the stand-in machine and an in-memory
    profile."""

    def setUp(self):
        super().setUp()
        p = mock.patch.object(hardware.gpumode, "status", return_value={})
        p.start()
        self.addCleanup(p.stop)
        self.profile: dict = {}
        for name, kw in (("load_profile", {"side_effect": lambda: (dict(self.profile), None)}),
                         ("save_profile", {"side_effect": self._save}),
                         ("_hw", {"new": Hardware()})):
            p = mock.patch.object(server, name, **kw)
            p.start()
            self.addCleanup(p.stop)

    def _save(self, prof):
        self.profile = dict(prof)
        return "p"

    def test_a_users_preset_sets_mode_cpu_and_gpu(self):
        self.profile = {presets.KEY: [mine(cpu_power_w=CPU, gpu_ctgp_offset=10)]}
        out = server.apply_preset("user-cool")
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["applied"], "user-cool")
        self.assertEqual((self.m.mode, self.m.cpu, self.m.gpu), ("quiet", CPU, 10))
        self.assertEqual(self.profile[presets.LAST_KEY], "user-cool")
        self.assertIs(self.profile["cpu_power_system"], False)
        self.assertEqual(self.profile["cpu_power_w"], CPU)

    def test_a_builtin_hands_power_back_to_the_system(self):
        self.profile = {"cpu_power_system": False, "cpu_power_w": CPU,
                        "gpu_power_system": False, "gpu_ctgp_offset": 10}
        self.m.cpu, self.m.gpu = dict(CPU), 10
        out = server.apply_preset("fast")
        self.assertTrue(out["ok"], out)
        self.assertIn(("release cpu",), self.m.log)
        self.assertIn(("release gpu",), self.m.log)
        self.assertIsNone(self.m.gpu)
        self.assertIs(self.profile["cpu_power_system"], True)
        self.assertEqual(out["applied"], "fast")

    def test_the_fans_are_left_as_they_are(self):
        self.profile = {"fan_curve_system": False, "fan_curve_cpu": CURVE_L,
                        "fan_curve_gpu": CURVE_L, "fan_boost": True}
        out = server.apply_preset("quiet")
        self.assertTrue(out["ok"], out)
        self.assertNotIn(("release curves",), self.m.log)
        self.assertIsNotNone(self.m.curves, "the user's curves weren't put back")
        self.assertIs(self.m.boost, True, "the saved fan boost wasn't put back")
        self.assertIs(self.profile["fan_curve_system"], False)

    def test_an_unknown_preset_writes_nothing(self):
        out = server.apply_preset("turbo")
        self.assertFalse(out["ok"])
        self.assertEqual(self.m.log, [])
        self.assertEqual(self.profile, {})

    def test_the_button_walks_each_modes_active_preset(self):
        self.profile = {presets.KEY: [mine()], presets.ACTIVE_KEY: {"quiet": "user-cool"}}
        self.m.mode = "even"
        server._on_profile_button()
        self.assertEqual((self.m.mode, self.profile[presets.LAST_KEY]), ("quiet", "user-cool"))
        server._on_profile_button()
        self.assertEqual((self.m.mode, self.profile[presets.LAST_KEY]), ("fast", "fast"))
        server._on_profile_button()
        self.assertEqual(self.m.mode, "even")

    def test_the_button_skips_what_isnt_active(self):
        self.profile = {presets.KEY: [mine()]}
        self.m.mode = "even"
        server._on_profile_button()
        self.assertEqual(self.profile[presets.LAST_KEY], "quiet")
        server._on_profile_button()
        self.assertEqual(self.m.mode, "fast")

    def test_applying_one_makes_it_its_modes_active_one(self):
        self.profile = {presets.KEY: [mine()]}
        server.apply_preset("user-cool")
        self.assertEqual(self.profile[presets.ACTIVE_KEY], {"quiet": "user-cool"})
        server.apply_preset("quiet")
        self.assertNotIn(presets.ACTIVE_KEY, self.profile)

    def test_from_custom_the_button_moves_on_from_the_mode_in_force(self):
        self.profile = {presets.KEY: [mine()], presets.LAST_KEY: "user-cool",
                        "gpu_power_system": False, "gpu_ctgp_offset": 7}
        self.m.mode, self.m.gpu = "quiet", 7
        server._on_profile_button()
        self.assertEqual(self.m.mode, "fast")
        self.assertEqual(self.profile[presets.LAST_KEY], "fast")

    def test_from_custom_without_one_it_moves_on_from_the_mode(self):
        self.profile = {"gpu_power_system": False, "gpu_ctgp_offset": 7}
        self.m.mode, self.m.gpu = "even", 7
        server._on_profile_button()
        self.assertEqual(self.m.mode, "quiet")

    def test_it_says_so_on_the_desktop(self):
        with mock.patch.object(server.notify, "notify") as n:
            server.apply_preset("quiet")
        n.assert_called_once_with("Preset Quiet applied")

    def test_with_the_presets_icon(self):
        with mock.patch.object(server.notify, "notify") as n:
            server.apply_preset("fast")
        n.assert_called_once_with("Preset ⚡ Fast applied")

    def test_and_says_what_didnt_take(self):
        self.m.fail = "the EC said no"
        with mock.patch.object(server.notify, "notify") as n:
            out = server.apply_preset("quiet")
        self.assertFalse(out["ok"])
        summary, body = n.call_args.args
        self.assertIn("Quiet", summary)
        self.assertIn("the EC said no", body)

    def test_a_window_learns_of_it_from_telemetry(self):
        before = server._preset_seq[0]
        server.apply_preset("quiet")
        self.assertEqual(server._preset_seq[0], before + 1)


class Editing(Applying):
    """server.edit_presets and edit_fan_profiles: the profile changes,
    nothing is written to the machine."""

    def test_save_takes_whats_in_force(self):
        self.profile = {"native_mode": "fast", "cpu_power_system": False,
                        "cpu_power_w": CPU}
        self.m.mode = "fast"
        body, code = server.edit_presets("save", {"name": "Mine"})
        self.assertEqual(code, 200, body)
        self.assertEqual(self.profile[presets.KEY],
                         [{"id": "user-mine", "label": "Mine", "base": "fast",
                           "cpu_power_w": CPU}])
        self.assertEqual(body["applied"], "user-mine")
        self.assertEqual(self.profile[presets.ACTIVE_KEY], {"fast": "user-mine"})
        self.assertEqual(self.m.log, [])

    def test_save_takes_explicit_settings(self):
        body, code = server.edit_presets(
            "save", {"name": "Mine", "base": "even", "gpu_ctgp_offset": 20})
        self.assertEqual(code, 200, body)
        self.assertEqual(self.profile[presets.KEY][0]["gpu_ctgp_offset"], 20)
        self.assertNotIn(presets.LAST_KEY, self.profile)

    def test_a_refusal_is_a_400_and_saves_nothing(self):
        body, code = server.edit_presets("delete", {"id": "fast"})
        self.assertEqual(code, 400)
        self.assertIn("own", body["error"])
        self.assertEqual(self.profile, {})

    def test_activate_marks_it_without_applying_it(self):
        self.profile = {presets.KEY: [mine()]}
        self.m.mode = "fast"
        body, code = server.edit_presets("activate", {"id": "user-cool"})
        self.assertEqual(code, 200, body)
        self.assertEqual(self.profile[presets.ACTIVE_KEY], {"quiet": "user-cool"})
        self.assertEqual(self.m.log, [])
        self.assertEqual(body["applied"], "fast")
        self.assertTrue(next(d for d in body["presets"] if d["id"] == "user-cool")["active"])

    def test_activate_an_unknown_one_is_a_400(self):
        self.assertEqual(server.edit_presets("activate", {"id": "user-nope"})[1], 400)
        self.assertEqual(self.profile, {})

    def test_rename_and_delete(self):
        self.profile = {presets.KEY: [mine()]}
        self.assertEqual(server.edit_presets("rename", {"id": "user-cool",
                                                        "name": "Chill"})[1], 200)
        self.assertEqual(self.profile[presets.KEY][0]["label"], "Chill")
        self.assertEqual(server.edit_presets("delete", {"id": "user-cool"})[1], 200)
        self.assertEqual(self.profile[presets.KEY], [])

    def test_fan_profiles_save_and_delete(self):
        curves = {"cpu": CURVE_L, "gpu": CURVE_L}
        body, code = server.edit_fan_profiles("save", {"name": "Hush", "curves": curves})
        self.assertEqual(code, 200, body)
        self.assertEqual([p["name"] for p in body["profiles"]], ["quiet", "Hush"])
        body, code = server.edit_fan_profiles("delete", {"name": "Hush"})
        self.assertEqual(code, 200, body)
        self.assertEqual(self.profile["fan_profiles"], {})
        self.assertEqual(self.m.log, [])

    def test_a_bad_fan_profile_is_a_400(self):
        for payload in ({"name": "quiet", "curves": {"cpu": CURVE_L, "gpu": CURVE_L}},
                        {"name": "A", "curves": {"cpu": CURVE_L}},
                        {"name": "A", "curves": {"cpu": [[0, 0, 0]], "gpu": CURVE_L}},
                        {"name": "", "curves": {"cpu": CURVE_L, "gpu": CURVE_L}}):
            with self.subTest(payload=payload):
                self.assertEqual(server.edit_fan_profiles("save", payload)[0]["ok"], False)
                self.assertEqual(server.edit_fan_profiles("save", payload)[1], 400)
        self.assertEqual(server.edit_fan_profiles("delete", {"name": "quiet"})[1], 400)
        self.assertEqual(self.profile, {})

    def test_no_fan_curves_no_fan_profiles(self):
        machine.pin(detected(StubMachine()))
        body, code = server.edit_fan_profiles("delete", {"name": "x"})
        self.assertEqual(code, 400)


if __name__ == "__main__":
    unittest.main()
