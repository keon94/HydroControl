# SPDX-License-Identifier: MIT
"""Presets: the machine's own modes, and the user's presets derived from them.

The rules under test:
- the built-in presets are the machine's modes, in their order, with the
  CPU limits config/ gives a mode, and the rest left to the system;
- a user preset is a mode plus, optionally, CPU and GPU power the machine
  takes; one that no longer fits the machine isn't offered;
- putting a preset in force hands what it leaves to the system back to it,
  and never touches the fans;
- what's in force is named by the preset it matches, else Custom;
- names are the user's, unique, and the machine's can't be changed;
- each mode is a category, its built-in and the user's made from it, with
  one active (not necessarily applied); the button walks the categories,
  putting each one's active preset in force;
- each preset has settings for each cooling (air, and a dock's): the ones
  in force follow the cooling, and the dock connecting or leaving puts the
  running preset's other settings in force.
"""

import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest import mock

from engine.battery import events as battery_events
from engine.core import hardware, machine
from engine.core.hardware import Hardware
from engine.performance import presets, service, tools
from engine.performance.modes import describe as modes_of
from engine.performance.models import ToolRun
from engine.server import daemon
from engine.server.daemon import Daemon
from tests.engine import daemon_stub
from tests.engine.daemon_stub import Gate
from tests.engine.test_tools import listed
from tests.engine import stub_machine
from tests.engine.stub_machine import CURVE, NoModes, StubMachine, StubPower, detected

CPU = {"sustained": 90, "short": 110}
NO_TOOLS = {"cpu_tools_system": True, "gpu_tools_system": True}
CURVE_L = [list(p) for p in CURVE]
C, G = [{"name": "False", "args": ""}], [{"name": "Echo", "args": "x"}]


def mine(*, cooling=None, **over) -> dict:
    """The user's preset "Cool", its id, label and base as `over` gives
    them; the rest of `over` are its air settings, unless `cooling` gives
    each cooling's."""
    head = {k: over.pop(k) for k in ("id", "label", "base") if k in over}
    return {"id": "user-cool", "label": "Cool", "base": "quiet", **head,
            "cooling": cooling if cooling is not None else {"air": over}}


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
                          "gpu_power_system": True, **NO_TOOLS})

    def test_a_group_the_machine_lacks_isnt_mentioned(self):
        m = StubMachine()
        self.assertEqual(presets.settings_for(m, presets.find(m, {}, "even")),
                         {"native_mode": "even", **NO_TOOLS})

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
                          "gpu_ctgp_offset": 10, **NO_TOOLS})

    def test_one_that_doesnt_fit_is_not_offered(self):
        bad = [mine(base="turbo"), mine(id="user-a", label="A", gpu_ctgp_offset=99),
               mine(id="user-b", label="B", cpu_power_w={"sustained": 90}),
               "junk", mine(id="user-c", label="C")]
        got = [p.id for p in presets.user(self.m, {presets.KEY: bad})]
        self.assertEqual(got, ["user-c"])

    def test_the_summary_says_what_it_sets(self):
        p = presets.user(self.m, {presets.KEY: [mine(cpu_power_w=CPU)]})[0]
        self.assertEqual(presets.summary(self.m, p),
                         "Quiet mode, CPU 90 / 110 W, GPU: system, fans: system")


class Saving(Base):

    def test_save_adds_with_an_id_from_the_name(self):
        prof, p = presets.save(self.m, {}, "  My  Game ", "fast", CPU, 5)
        self.assertEqual(p.id, "user-my-game")
        self.assertEqual(p.label, "My Game")
        self.assertEqual(prof[presets.KEY], [{
            "id": "user-my-game", "label": "My Game", "base": "fast",
            "cooling": {"air": {"cpu_power_w": CPU, "gpu_ctgp_offset": 5}}}])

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
        self.assertEqual([r["cooling"]["air"].get("gpu_ctgp_offset")
                          for r in prof[presets.KEY]], [9])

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


WET = {"cooling": {"air": {"gpu_ctgp_offset": 5},
                   "water": {"cpu_power_w": CPU, "gpu_ctgp_offset": 25}}}
BOTH = ["air", "water"]


class Coolings(Base):
    """One preset, settings for each cooling: (base, id, cooling) is unique."""

    def test_each_cooling_has_its_own(self):
        prof = {presets.KEY: [mine(**WET)]}
        air = presets.find(self.m, prof, "user-cool", "air")
        wet = presets.find(self.m, prof, "user-cool", "water")
        self.assertEqual((air.cpu_power_w, air.gpu_ctgp_offset), (None, 5))
        self.assertEqual((wet.cpu_power_w, wet.gpu_ctgp_offset), (CPU, 25))
        self.assertEqual((air.cooling, wet.cooling), ("air", "water"))
        self.assertEqual((air.id, air.base), (wet.id, wet.base))

    def test_a_cooling_it_has_none_for_takes_its_air_settings(self):
        prof = {presets.KEY: [mine(cooling={"air": {"gpu_ctgp_offset": 5}})]}
        self.assertEqual(presets.find(self.m, prof, "user-cool", "water").gpu_ctgp_offset, 5)

    def test_one_cooling_that_doesnt_fit_hides_the_preset(self):
        bad = mine(cooling={"air": {}, "water": {"gpu_ctgp_offset": 999}})
        self.assertIsNone(presets.find(self.m, {presets.KEY: [bad]}, "user-cool", "air"))

    def test_builtins_are_the_same_in_each(self):
        for c in BOTH:
            p = presets.find(self.m, {}, "fast", c)
            self.assertEqual((p.cpu_power_w, p.gpu_ctgp_offset, p.cooling), (None, None, c))

    def test_matched_by_the_coolings_settings(self):
        prof = {presets.KEY: [mine(**WET)], "native_mode": "quiet",
                "cpu_power_system": False, "cpu_power_w": CPU,
                "gpu_power_system": False, "gpu_ctgp_offset": 25}
        state = {"native_mode": "quiet"}
        self.assertEqual(presets.match(self.m, prof, state, "water"), "user-cool")
        self.assertEqual(presets.match(self.m, prof, state, "air"), presets.CUSTOM)

    def test_described_with_each_coolings_settings(self):
        d = {x["id"]: x for x in presets.describe(
            self.m, {presets.KEY: [mine(**WET)]}, "water", BOTH)}["user-cool"]
        self.assertEqual(d["gpu_ctgp_offset"], 25, "the top isn't the cooling in force")
        self.assertEqual(d["cooling"]["air"]["gpu_ctgp_offset"], 5)
        self.assertEqual(d["cooling"]["water"]["cpu_power_w"], CPU)
        self.assertIn("+25 W", d["cooling"]["water"]["desc"])

    def test_saving_one_cooling_keeps_the_other(self):
        prof = {presets.KEY: [mine(**WET)]}
        prof, p = presets.save(self.m, prof, "Cool", "quiet", None, 12,
                               pid="user-cool", cooling="water", coolings=BOTH)
        blocks = prof[presets.KEY][0]["cooling"]
        self.assertEqual(blocks["water"], {"gpu_ctgp_offset": 12})
        self.assertEqual(blocks["air"], {"gpu_ctgp_offset": 5})
        self.assertEqual(p.cooling, "water")

    def test_saving_one_cooling_keeps_the_rest(self):
        prof = {presets.KEY: [mine(gpu_ctgp_offset=7)]}
        prof, _ = presets.save(self.m, prof, "Cool", "quiet", None, 12,
                               pid="user-cool", cooling="water", coolings=BOTH)
        self.assertEqual(prof[presets.KEY][0]["cooling"],
                         {"air": {"gpu_ctgp_offset": 7}, "water": {"gpu_ctgp_offset": 12}})

    def test_a_new_preset_has_every_cooling(self):
        prof, _ = presets.save(self.m, {}, "New", "fast", None, 8, coolings=BOTH)
        self.assertEqual(prof[presets.KEY][0]["cooling"],
                         {"air": {"gpu_ctgp_offset": 8}, "water": {"gpu_ctgp_offset": 8}})

    def test_a_new_preset_with_each_its_own(self):
        prof, _ = presets.save(self.m, {}, "New", "fast", coolings=BOTH, variants={
            "air": {"gpu_ctgp_offset": 1}, "water": {"cpu_power_w": CPU}})
        self.assertEqual(prof[presets.KEY][0]["cooling"],
                         {"air": {"gpu_ctgp_offset": 1}, "water": {"cpu_power_w": CPU}})

    def test_a_bad_cooling_block_is_refused(self):
        with self.assertRaises(presets.PresetError):
            presets.save(self.m, {}, "New", "fast", coolings=BOTH,
                         variants={"water": {"gpu_ctgp_offset": 999}})


class Following(Base):
    """presets.to_follow: what the dock connecting or leaving puts in force."""

    def state(self, gpu=None, mode="quiet"):
        prof = {presets.KEY: [mine(**WET)], "native_mode": mode,
                presets.ACTIVE_KEY: {"quiet": "user-cool"}}
        if gpu is not None:
            prof.update(gpu_power_system=False, gpu_ctgp_offset=gpu)
        return prof, {"native_mode": mode}

    def test_the_running_preset_follows(self):
        prof, st = self.state(gpu=5)                         # user-cool on air
        self.assertEqual(presets.to_follow(self.m, prof, st, "air", "water", BOTH),
                         "user-cool")

    def test_custom_takes_the_modes_active_one(self):
        prof, st = self.state(gpu=3)                         # nothing's settings
        self.assertEqual(presets.to_follow(self.m, prof, st, "air", "water", BOTH),
                         "user-cool")
        prof, st = self.state(gpu=3, mode="fast")
        self.assertEqual(presets.to_follow(self.m, prof, st, "air", "water", BOTH), "fast")

    def test_at_start_only_a_preset_left_on_the_other_coolings(self):
        prof, st = self.state(gpu=5)                         # air's, and it's water now
        self.assertEqual(presets.to_follow(self.m, prof, st, None, "water", BOTH),
                         "user-cool")
        prof, st = self.state(gpu=25)                        # already water's
        self.assertIsNone(presets.to_follow(self.m, prof, st, None, "water", BOTH))
        prof, st = self.state(gpu=3)                         # Custom: left alone
        self.assertIsNone(presets.to_follow(self.m, prof, st, None, "water", BOTH))


class OnPower(Base):
    """The preset a change to mains, USB-C or battery puts in force."""

    def test_none_named_at_first(self):
        self.assertEqual(presets.on_power({}), {"ac": None, "usbc": None, "battery": None})
        self.assertIsNone(presets.for_power(self.m, {}, "battery"))

    def test_named_for_one_source(self):
        prof = presets.set_on_power(self.m, {presets.KEY: [mine()]}, "battery", "user-cool")
        self.assertEqual(presets.on_power(prof), {"ac": None, "usbc": None, "battery": "user-cool"})
        self.assertEqual(presets.for_power(self.m, prof, "battery"), "user-cool")
        self.assertIsNone(presets.for_power(self.m, prof, "ac"))

    def test_usb_c_is_a_source_of_its_own(self):
        prof = presets.set_on_power(self.m, {}, "usbc", "fast")
        self.assertEqual(presets.for_power(self.m, prof, "usbc"), "fast")
        self.assertIsNone(presets.for_power(self.m, prof, "ac"))
        self.assertIsNone(presets.for_power(self.m, prof, "battery"))

    def test_a_builtin_can_be_named(self):
        prof = presets.set_on_power(self.m, {}, "ac", "fast")
        self.assertEqual(presets.for_power(self.m, prof, "ac"), "fast")

    def test_naming_none_takes_it_away(self):
        prof = presets.set_on_power(self.m, {}, "ac", "fast")
        prof = presets.set_on_power(self.m, prof, "ac", None)
        self.assertNotIn(presets.ON_POWER_KEY, prof)

    def test_unknown_preset_or_source_refused(self):
        with self.assertRaises(presets.PresetError):
            presets.set_on_power(self.m, {}, "ac", "user-gone")
        with self.assertRaises(presets.PresetError):
            presets.set_on_power(self.m, {}, "usb", "fast")

    def test_deleting_the_preset_unnames_it(self):
        prof = presets.set_on_power(self.m, {presets.KEY: [mine()]}, "battery", "user-cool")
        prof = presets.set_on_power(self.m, prof, "ac", "fast")
        prof = presets.delete(prof, "user-cool")
        self.assertEqual(presets.on_power(prof), {"ac": "fast", "usbc": None, "battery": None})

    def test_one_gone_by_hand_is_ignored(self):
        prof = {presets.ON_POWER_KEY: {"battery": "user-gone"}}
        self.assertIsNone(presets.for_power(self.m, prof, "battery"))


class ServerStub(Base):
    """The daemon against the stand-in machine and an in-memory profile:
    `self.profile` is what's saved, `self.cooling` the cooling in force
    and `self.kinds` the coolings the machine has (the dock's, from
    config/, unless a test names them)."""

    def setUp(self):
        super().setUp()
        p = mock.patch.object(hardware.gpumode, "status", return_value={})
        p.start()
        self.addCleanup(p.stop)
        self.profile: dict = {}
        self.cooling, self.kinds = daemon.cooling_now, daemon.coolings
        saved = SimpleNamespace(load=lambda: (dict(self.profile), None), save=self._save,
                                update=lambda change: self._save(change(dict(self.profile))), where="p")
        self.d = Daemon(hw=Hardware(), profiles=saved, gate=Gate(),
                        cooling=lambda: self.cooling(), kinds=lambda: self.kinds())

    def _save(self, prof):
        self.profile = dict(prof)
        return "p"


class RefusedOnPower(ServerStub):
    """A mode the firmware won't take on a power source (config:
    modes.<id>.refused_on): neither it nor a preset of it is written
    there, nor named for it; the button passes it by."""

    def setUp(self):
        super().setUp()
        modes = [replace(m, refused_on=("battery",)) if m.id == "fast" else m
                 for m in stub_machine.MODES]
        for p in (mock.patch.object(stub_machine, "MODES", modes),
                  mock.patch.object(battery_events.power_source, "state", "battery")):
            p.start()
            self.addCleanup(p.stop)
        self.m.mode = "even"

    def test_a_preset_of_it_is_refused_before_any_write(self):
        out = self.d.presets.apply("fast")
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "Fast can't be used on battery: "
                                       "the firmware keeps the mode it's in")
        self.assertEqual((self.m.mode, self.m.log), ("even", []))

    def test_on_another_source_or_none_known_it_goes(self):
        for source in ("ac", "usbc", None):
            battery_events.power_source.state = source
            self.m.mode = "even"
            self.assertTrue(self.d.presets.apply("fast")["ok"], source)
            self.assertEqual(self.m.mode, "fast")

    def test_the_mode_itself_is_refused(self):
        self.assertFalse(self.d.presets.apply_native("fast")["ok"])
        self.assertEqual(self.m.mode, "even")

    def test_it_cant_be_named_for_that_source(self):
        body, code = self.d.presets.edit("on-power", {"source": "battery", "id": "fast"})
        self.assertEqual(code, 400)
        self.assertIn("can't be used on battery", body["error"])
        body, code = self.d.presets.edit("on-power", {"source": "usbc", "id": "fast"})
        self.assertEqual((code, body["on_power"]["usbc"]), (200, "fast"))

    def test_the_button_passes_it_by(self):
        self.m.mode = "quiet"
        self.d.presets.cycle()                     # quiet -> (fast) -> even
        self.assertEqual(self.m.mode, "even")

    def test_the_ui_is_told(self):
        told = {d["id"]: d["refused_on"] for d in modes_of(self.m)}
        self.assertEqual(told, {"fast": ["battery"], "even": [], "quiet": []})


class Applying(ServerStub):
    """PresetService.apply, and the profile button."""

    def test_a_users_preset_sets_mode_cpu_and_gpu(self):
        self.profile = {presets.KEY: [mine(cpu_power_w=CPU, gpu_ctgp_offset=10)]}
        out = self.d.presets.apply("user-cool")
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
        out = self.d.presets.apply("fast")
        self.assertTrue(out["ok"], out)
        self.assertIn(("release cpu",), self.m.log)
        self.assertIn(("release gpu",), self.m.log)
        self.assertIsNone(self.m.gpu)
        self.assertIs(self.profile["cpu_power_system"], True)
        self.assertEqual(out["applied"], "fast")

    def test_a_builtin_hands_the_fans_to_the_system_and_keeps_boost(self):
        self.profile = {"fan_curve_system": False, "fan_curve_cpu": CURVE_L,
                        "fan_curve_gpu": CURVE_L, "fan_boost": True, "fan_profile": "quiet"}
        out = self.d.presets.apply("quiet")
        self.assertTrue(out["ok"], out)
        self.assertIn(("release curves",), self.m.log)
        self.assertIs(self.m.boost, True, "the saved fan boost wasn't put back")
        self.assertIs(self.profile["fan_curve_system"], True)
        self.assertNotIn("fan_profile", self.profile)

    def test_an_unknown_preset_writes_nothing(self):
        out = self.d.presets.apply("turbo")
        self.assertFalse(out["ok"])
        self.assertEqual(self.m.log, [])
        self.assertEqual(self.profile, {})

    def test_the_button_walks_each_modes_active_preset(self):
        self.profile = {presets.KEY: [mine()], presets.ACTIVE_KEY: {"quiet": "user-cool"}}
        self.m.mode = "even"
        self.d.presets.cycle()
        self.assertEqual((self.m.mode, self.profile[presets.LAST_KEY]), ("quiet", "user-cool"))
        self.d.presets.cycle()
        self.assertEqual((self.m.mode, self.profile[presets.LAST_KEY]), ("fast", "fast"))
        self.d.presets.cycle()
        self.assertEqual(self.m.mode, "even")

    def test_the_button_skips_what_isnt_active(self):
        self.profile = {presets.KEY: [mine()]}
        self.m.mode = "even"
        self.d.presets.cycle()
        self.assertEqual(self.profile[presets.LAST_KEY], "quiet")
        self.d.presets.cycle()
        self.assertEqual(self.m.mode, "fast")

    def test_applying_one_makes_it_its_modes_active_one(self):
        self.profile = {presets.KEY: [mine()]}
        self.d.presets.apply("user-cool")
        self.assertEqual(self.profile[presets.ACTIVE_KEY], {"quiet": "user-cool"})
        self.d.presets.apply("quiet")
        self.assertNotIn(presets.ACTIVE_KEY, self.profile)

    def test_from_custom_the_button_moves_on_from_the_mode_in_force(self):
        self.profile = {presets.KEY: [mine()], presets.LAST_KEY: "user-cool",
                        "gpu_power_system": False, "gpu_ctgp_offset": 7}
        self.m.mode, self.m.gpu = "quiet", 7
        self.d.presets.cycle()
        self.assertEqual(self.m.mode, "fast")
        self.assertEqual(self.profile[presets.LAST_KEY], "fast")

    def test_from_custom_without_one_it_moves_on_from_the_mode(self):
        self.profile = {"gpu_power_system": False, "gpu_ctgp_offset": 7}
        self.m.mode, self.m.gpu = "even", 7
        self.d.presets.cycle()
        self.assertEqual(self.m.mode, "quiet")

    def test_it_says_so_on_the_desktop(self):
        with mock.patch.object(service.notify, "notify") as n:
            self.d.presets.apply("quiet")
        n.assert_called_once_with("Preset Quiet applied")

    def test_with_the_presets_icon(self):
        with mock.patch.object(service.notify, "notify") as n:
            self.d.presets.apply("fast")
        n.assert_called_once_with("Preset ⚡ Fast applied")

    def test_and_says_what_didnt_take(self):
        self.m.fail = "the EC said no"
        with mock.patch.object(service.notify, "notify") as n:
            out = self.d.presets.apply("quiet")
        self.assertFalse(out["ok"])
        summary, body = n.call_args.args
        self.assertIn("Quiet", summary)
        self.assertIn("the EC said no", body)

    def test_a_window_learns_of_it_from_telemetry(self):
        before = self.d.presets.seq
        self.d.presets.apply("quiet")
        self.assertEqual(self.d.presets.seq, before + 1)


class CoolingApplying(ServerStub):
    """The daemon, with a dock: what's applied is the cooling's."""

    def setUp(self):
        super().setUp()
        from engine.dock import events as dock_events
        from vendors.models import Cooling
        self.water = Cooling("water", "Water", "💧")
        self.watch = dock_events.cooling
        was = self.watch.state
        self.addCleanup(setattr, self.watch, "state", was)
        self.watch.state = "water"
        self.kinds = lambda: [dock_events.AIR, self.water]
        self.profile = {presets.KEY: [mine(**WET)]}

    def test_applies_the_settings_for_the_cooling_in_force(self):
        out = self.d.presets.apply("user-cool")
        self.assertTrue(out["ok"], out)
        self.assertEqual((self.m.cpu, self.m.gpu), (CPU, 25))
        self.assertEqual((out["cooling"], out["applied"]), ("water", "user-cool"))
        self.watch.state = "air"
        self.d.presets.apply("user-cool")
        self.assertEqual(self.m.gpu, 5)

    def test_the_notification_names_the_cooling(self):
        with mock.patch.object(service.notify, "notify") as n:
            self.d.presets.apply("user-cool")
        self.assertEqual(n.call_args[0][0], "Preset Cool (💧 Water) applied")

    def test_the_dock_leaving_puts_the_air_settings_in_force(self):
        self.d.presets.apply("user-cool")                     # on water
        self.watch.state = "air"
        self.d.presets.follow_cooling("water", "air")
        self.assertEqual((self.m.cpu, self.m.gpu), (None, 5))
        self.assertEqual(self.profile[presets.LAST_KEY], "user-cool")

    def test_at_start_nothing_moves_if_its_already_right(self):
        self.d.presets.apply("user-cool")
        self.m.log.clear()
        self.d.presets.follow_cooling(None, "water")
        self.assertEqual(self.m.log, [])

    def test_updating_a_preset_from_whats_running_changes_this_cooling_only(self):
        self.d.presets.apply("user-cool")
        self.profile["gpu_ctgp_offset"] = 20
        body, code = self.d.presets.edit("save", {"id": "user-cool", "name": "Cool"})
        self.assertEqual(code, 200, body)
        blocks = self.profile[presets.KEY][0]["cooling"]
        self.assertEqual(blocks["water"]["gpu_ctgp_offset"], 20)
        self.assertEqual(blocks["air"], {"gpu_ctgp_offset": 5})

    def test_a_new_preset_from_whats_running_has_it_in_both(self):
        self.d.presets.apply("user-cool")
        body, code = self.d.presets.edit("save", {"name": "Copy"})
        self.assertEqual(code, 200, body)
        blocks = self.profile[presets.KEY][1]["cooling"]
        self.assertEqual(blocks["air"], blocks["water"])

    def test_variants_for_a_cooling_the_machine_lacks_are_refused(self):
        body, code = self.d.presets.edit("save", {
            "name": "X", "base": "fast", "variants": {"ice": {}}})
        self.assertEqual(code, 400, body)

    def test_described_with_both(self):
        body, _ = self.d.presets.edit("activate", {"id": "user-cool"})
        d = next(p for p in body["presets"] if p["id"] == "user-cool")
        self.assertEqual(set(d["cooling"]), {"air", "water"})


class PowerFollowing(ServerStub):
    """PresetService.follow_power: mains or battery changed."""

    def setUp(self):
        super().setUp()
        self.profile = {presets.KEY: [mine(cpu_power_w=CPU, gpu_ctgp_offset=10)]}

    def test_the_preset_named_for_battery_goes_in_force(self):
        body, code = self.d.presets.edit("on-power", {"source": "battery", "id": "user-cool"})
        self.assertEqual((code, body["on_power"]["battery"]), (200, "user-cool"))
        self.d.presets.follow_power("ac", "battery")
        self.assertEqual((self.m.mode, self.m.cpu, self.m.gpu), ("quiet", CPU, 10))
        self.assertEqual(self.profile[presets.LAST_KEY], "user-cool")

    def test_none_named_nothing_changes(self):
        self.d.presets.edit("on-power", {"source": "battery", "id": "user-cool"})
        self.m.log.clear()
        self.d.presets.follow_power("battery", "ac")
        self.assertEqual(self.m.log, [])

    def test_at_start_nothing_is_applied(self):
        self.d.presets.edit("on-power", {"source": "ac", "id": "fast"})
        self.m.log.clear()
        self.d.presets.follow_power(None, "ac")              # none seen before
        self.assertEqual(self.m.log, [])
        self.assertEqual(self.profile[presets.POWER_SEEN_KEY], "ac")
        self.d.presets.follow_power(None, "ac")              # a restart, still on mains
        self.assertEqual(self.m.log, [])

    def test_a_change_while_the_service_was_off_is_followed_at_start(self):
        """Shut down plugged in, booted on battery: the battery's preset."""
        self.d.presets.edit("on-power", {"source": "battery", "id": "user-cool"})
        self.profile[presets.POWER_SEEN_KEY] = "ac"
        with self.assertLogs(service.log, "INFO") as logs:
            self.d.presets.follow_power(None, "battery")
        self.assertEqual((self.m.mode, self.m.cpu), ("quiet", CPU))
        self.assertEqual(self.profile[presets.POWER_SEEN_KEY], "battery")
        self.assertIn("INFO:openchassis.presets:preset none -> user-cool (air): power ac -> battery "
                      "(changed while the service wasn't running)", logs.output)

    def test_each_switch_says_what_it_was_why(self):
        self.d.presets.edit("on-power", {"source": "battery", "id": "user-cool"})
        self.d.presets.apply("fast")
        with self.assertLogs(service.log, "INFO") as logs:
            self.d.presets.follow_power("ac", "battery", "kernel: change ADP1, change BAT0")
            self.d.presets.follow_power("battery", "ac", "kernel: change ADP1")
        self.assertEqual(logs.output[0], "INFO:openchassis.presets:preset fast -> user-cool (air): "
                         "power ac -> battery (kernel: change ADP1, change BAT0)")
        self.assertIn("INFO:openchassis.presets:power battery -> ac (kernel: change ADP1): "
                      "no preset named for ac, the one running stays", logs.output)
        self.assertEqual(self.profile[presets.POWER_SEEN_KEY], "ac")

    def test_the_daemon_hands_on_the_cause_and_checks_power_first_at_start(self):
        from engine.core.models import Transition
        power, cooling = (SimpleNamespace(_subs=[], state=s) for s in ("ac", "air"))
        for w in (power, cooling):
            w.subscribe = w._subs.append
        hub = mock.Mock()
        with mock.patch.object(daemon.events, "hub", hub), \
             mock.patch.object(daemon.battery_events, "power_source", power), \
             mock.patch.object(daemon.dock_events, "cooling", cooling), \
             mock.patch.object(self.d.presets, "follow_power") as fp, \
             mock.patch.object(self.d.presets, "follow_cooling") as fc:
            self.d._subscribe()
            power._subs[0](Transition("power source", "ac", "battery", "kernel: change ADP1"))
            fp.assert_called_once_with("ac", "battery", "kernel: change ADP1")
            starts = [c.args[0] for c in hub.on_start.call_args_list]
            fp.reset_mock()
            starts[0]()
            fp.assert_called_once_with(None, "ac")
            fc.assert_not_called()                     # power first, then the cooling
            starts[1]()
            fc.assert_called_once()

    def test_a_bad_source_is_refused(self):
        body, code = self.d.presets.edit("on-power", {"source": "solar", "id": "fast"})
        self.assertEqual(code, 400, body)


class BuiltinLimits(ServerStub):
    """A mode config/ gives CPU limits: its built-in holds the CPU to them."""

    EVEN = {"sustained": 60, "short": 80}

    def setUp(self):
        modes = [replace(m, cpu_power_w=dict(self.EVEN)) if m.id == "even" else m
                 for m in stub_machine.MODES]
        p = mock.patch.object(stub_machine, "MODES", modes)
        p.start()
        self.addCleanup(p.stop)
        super().setUp()

    def test_the_builtin_carries_them(self):
        got = {p.id: p.cpu_power_w for p in presets.builtin(self.m)}
        self.assertEqual(got, {"fast": None, "even": self.EVEN, "quiet": None})

    def test_putting_it_in_force_writes_them_with_the_mode(self):
        out = self.d.presets.apply("even")
        self.assertTrue(out["ok"], out)
        self.assertEqual((self.m.mode, self.m.cpu), ("even", self.EVEN))
        self.assertIs(self.profile["cpu_power_system"], False)
        self.assertEqual(out["applied"], "even")

    def test_another_builtin_hands_them_back(self):
        self.d.presets.apply("even")
        out = self.d.presets.apply("fast")
        self.assertTrue(out["ok"], out)
        self.assertIn(("release cpu",), self.m.log)
        self.assertIs(self.profile["cpu_power_system"], True)

    def test_the_mode_with_them_is_the_builtin(self):
        prof = {"cpu_power_system": False, "cpu_power_w": dict(self.EVEN)}
        self.assertEqual(presets.match(self.m, prof, {"native_mode": "even"}), "even")

    def test_the_mode_without_them_is_custom(self):
        self.assertEqual(presets.match(self.m, {}, {"native_mode": "even"}), presets.CUSTOM)

    def test_the_listing_route_names_them(self):
        """The page draws a preset of the user's from its mode's limits; the
        reply's model must carry them, or the route fails outright."""
        reply = daemon_stub.client(self.d).get("/api/presets")
        self.assertEqual(reply.status_code, 200, reply.text)
        got = {n["id"]: n["cpu_power_w"] for n in reply.json()["native"]}
        self.assertEqual(got, {"fast": None, "even": self.EVEN, "quiet": None})

    def test_a_machine_without_cpu_power_leaves_them(self):
        bare = StubMachine()
        self.assertTrue(all(p.cpu_power_w is None for p in presets.builtin(bare)))


class Editing(Applying):
    """PresetService.edit and FanService.edit: the profile changes,
    nothing is written to the machine."""

    def test_save_takes_whats_in_force(self):
        self.profile = {"native_mode": "fast", "cpu_power_system": False,
                        "cpu_power_w": CPU}
        self.m.mode = "fast"
        body, code = self.d.presets.edit("save", {"name": "Mine"})
        self.assertEqual(code, 200, body)
        self.assertEqual(self.profile[presets.KEY],
                         [{"id": "user-mine", "label": "Mine", "base": "fast",
                           "cooling": {"air": {"cpu_power_w": CPU}}}])
        self.assertEqual(body["applied"], "user-mine")
        self.assertEqual(self.profile[presets.ACTIVE_KEY], {"fast": "user-mine"})
        self.assertEqual(self.m.log, [])

    def test_save_takes_explicit_settings(self):
        body, code = self.d.presets.edit(
            "save", {"name": "Mine", "base": "even", "gpu_ctgp_offset": 20})
        self.assertEqual(code, 200, body)
        self.assertEqual(self.profile[presets.KEY][0]["cooling"]["air"]["gpu_ctgp_offset"], 20)
        self.assertNotIn(presets.LAST_KEY, self.profile)

    def test_a_refusal_is_a_400_and_saves_nothing(self):
        body, code = self.d.presets.edit("delete", {"id": "fast"})
        self.assertEqual(code, 400)
        self.assertIn("own", body["error"])
        self.assertEqual(self.profile, {})

    def test_activate_marks_it_without_applying_it(self):
        self.profile = {presets.KEY: [mine()]}
        self.m.mode = "fast"
        body, code = self.d.presets.edit("activate", {"id": "user-cool"})
        self.assertEqual(code, 200, body)
        self.assertEqual(self.profile[presets.ACTIVE_KEY], {"quiet": "user-cool"})
        self.assertEqual(self.m.log, [])
        self.assertEqual(body["applied"], "fast")
        self.assertTrue(next(d for d in body["presets"] if d["id"] == "user-cool")["active"])

    def test_activate_an_unknown_one_is_a_400(self):
        self.assertEqual(self.d.presets.edit("activate", {"id": "user-nope"})[1], 400)
        self.assertEqual(self.profile, {})

    def test_rename_and_delete(self):
        self.profile = {presets.KEY: [mine()]}
        self.assertEqual(self.d.presets.edit("rename", {"id": "user-cool",
                                                        "name": "Chill"})[1], 200)
        self.assertEqual(self.profile[presets.KEY][0]["label"], "Chill")
        self.assertEqual(self.d.presets.edit("delete", {"id": "user-cool"})[1], 200)
        self.assertEqual(self.profile[presets.KEY], [])

    def test_fan_profiles_save_and_delete(self):
        curves = {"cpu": CURVE_L, "gpu": CURVE_L}
        body, code = self.d.fans.edit("save", {"name": "Hush", "curves": curves})
        self.assertEqual(code, 200, body)
        self.assertEqual([p["name"] for p in body["profiles"]], ["quiet", "Hush"])
        body, code = self.d.fans.edit("delete", {"name": "Hush"})
        self.assertEqual(code, 200, body)
        self.assertEqual(self.profile["fan_profiles_by_cooling"], {"air": {}})
        self.assertEqual(self.m.log, [])

    def test_a_bad_fan_profile_is_a_400(self):
        for payload in ({"name": "quiet", "curves": {"cpu": CURVE_L, "gpu": CURVE_L}},
                        {"name": "A", "curves": {"cpu": CURVE_L}},
                        {"name": "A", "curves": {"cpu": [[0, 0, 0]], "gpu": CURVE_L}},
                        {"name": "", "curves": {"cpu": CURVE_L, "gpu": CURVE_L}}):
            with self.subTest(payload=payload):
                self.assertEqual(self.d.fans.edit("save", payload)[0]["ok"], False)
                self.assertEqual(self.d.fans.edit("save", payload)[1], 400)
        self.assertEqual(self.d.fans.edit("delete", {"name": "quiet"})[1], 400)
        self.assertEqual(self.profile, {})

    def test_no_fan_curves_no_fan_profiles(self):
        machine.pin(detected(StubMachine()))
        body, code = self.d.fans.edit("delete", {"name": "x"})
        self.assertEqual(code, 400)


class Tools(ServerStub):
    """A preset's CPU and GPU tools: saved with it, run when it's put in
    force, after the mode and before the app's own settings; only those
    config/app.yaml lists."""

    def setUp(self):
        super().setUp()
        self.ran, self.failing = [], set()
        listed(self)

        def run(key, tool, dry_run=False):
            self.m.log.append(("tool", key))
            self.ran.append(tool["name"])
            bad = tool["name"] in self.failing
            return ToolRun(key, tool["name"], tool["args"], ok=not bad,
                           said="exit 1\nno such profile" if bad else "")
        p = mock.patch.object(hardware.tools, "run", side_effect=run)
        p.start()
        self.addCleanup(p.stop)

    def test_they_run_after_the_mode_and_before_the_overrides(self):
        self.profile = {presets.KEY: [mine(cpu_power_w=CPU, cpu_tools=C, gpu_tools=G)]}
        self.m.mode = "even"
        out = self.d.presets.apply("user-cool")
        self.assertTrue(out["ok"], out)
        order = [e[0] for e in self.m.log if e[0] in ("mode", "tool", "cpu")]
        self.assertEqual(order[:4], ["mode", "tool", "tool", "cpu"], self.m.log)
        self.assertEqual(self.ran, ["False", "Echo"])

    def test_they_run_again_each_time_and_at_boot(self):
        self.profile = {presets.KEY: [mine(gpu_tools=G)]}
        self.d.presets.apply("user-cool")
        self.d.presets.apply("user-cool")
        self.assertEqual(self.ran, ["Echo", "Echo"])
        self.assertIs(self.profile["gpu_tools_system"], False)
        Hardware().apply(self.profile)                 # what boot and waking apply
        self.assertEqual(self.ran, ["Echo"] * 3)

    def test_a_builtin_turns_them_off(self):
        self.profile = {"gpu_tools_system": False, "gpu_tools": G}
        self.d.presets.apply("fast")
        self.assertEqual(self.ran, [])
        self.assertIs(self.profile["gpu_tools_system"], True)

    def test_one_not_listed_never_runs_whatever_the_profile_says(self):
        self.profile = {"gpu_tools_system": False, "gpu_tools": [{"name": "sh", "args": "-c id"}]}
        with self.assertLogs(tools.log, "WARNING"):
            Hardware().apply(self.profile)
        self.assertEqual(self.ran, [])

    def test_saved_per_cooling_and_shown_in_the_list(self):
        self.profile, p = presets.save(self.m, {}, "Lact", "quiet", cooling="air",
                                       gpu_tools=[{"name": "Echo", "args": " profile set x "},
                                                  {"name": "Echo", "args": "y"}])
        self.assertEqual(p.gpu_tools, [{"name": "Echo", "args": "profile set x"},
                                       {"name": "Echo", "args": "y"}])
        self.assertIsNone(p.cpu_tools)
        self.assertIn("GPU: Echo, Echo", presets.summary(self.m, p))
        for bad in ([{"name": "sh"}], [{"name": "Echo", "args": "'open"}], {"name": "Echo"}):
            with self.subTest(bad=bad), self.assertRaises(presets.PresetError):
                presets.save(self.m, {}, "Bad", "quiet", gpu_tools=bad)

    def test_whats_in_force_counts_the_tool(self):
        self.profile = {presets.KEY: [mine(gpu_tools=G), mine(id="user-b", label="B")]}
        self.d.presets.apply("user-cool")
        state = self.d.hw.read_state()
        self.assertEqual(presets.match(self.m, self.profile, state), "user-cool")

    def test_the_listing_offers_the_installed_ones(self):
        self.assertEqual(self.d.presets.listing()["tools"], {"cpu": ["False"], "gpu": ["Echo"]})

    def test_the_guarded_route_says_how_each_last_went(self):
        self.profile = {presets.KEY: [mine(cpu_tools=C, gpu_tools=G)]}
        self.failing = {"False"}
        out = self.d.presets.apply("user-cool")
        self.assertFalse(out["ok"])
        self.assertEqual(self.d.hw.tools.last(), {
            "cpu_tools": [{"name": "False", "args": "", "ok": False, "said": "exit 1\nno such profile"}],
            "gpu_tools": [{"name": "Echo", "args": "x", "ok": True, "said": ""}]})
        self.assertNotIn("tool_runs", self.d.presets.listing())   # an open GET: never there
        # The one that failed is still in force, to run again at boot.
        self.assertEqual((self.profile["cpu_tools_system"], self.profile["cpu_tools"]), (False, C))

    def test_never_drift(self):
        prof = {"gpu_tools_system": False, "gpu_tools": G}
        self.assertEqual(Hardware().drift(prof), {})


if __name__ == "__main__":
    unittest.main()
