# SPDX-License-Identifier: MIT
"""The CPU's temperature limit as a group (hardware.GROUP["cpu_temp_limit"])
and a part of presets: the system's until the user takes it, written and
read back, drift when something else moves it, released once on the switch
back, described by the machine (its label and range), and carried by a
preset."""

from engine.core import machine
from engine.core.hardware import Hardware
from engine.performance import power, presets
from tests.engine.stub_machine import StubPower, StubTemp, detected
from tests.engine.test_presets import ServerStub, mine
from vendors.protocols import check_class

MINE = {"cpu_temp_limit_system": False, "cpu_temp_offset_c": 10}


class Base(ServerStub):

    def setUp(self):
        super().setUp()
        self.m = StubTemp()
        machine.pin(detected(self.m))
        self.hw = Hardware()


class Group(Base):

    def test_the_stub_is_a_well_formed_class(self):
        self.assertEqual(check_class(StubTemp), [])

    def test_its_the_systems_until_taken(self):
        self.assertEqual(self.hw.apply({"cpu_temp_offset_c": 10}), [])
        self.assertEqual(self.m.log, [])

    def test_taken_it_is_written_and_reads_back(self):
        changes = self.hw.apply(MINE)
        self.assertEqual([(c.setting, c.ok) for c in changes], [("cpu_temp_offset_c", True)])
        self.assertEqual(self.m.log, [("temp", 10)])
        self.assertEqual(self.hw.read_state()["cpu_temp_offset_c"], 10)
        self.assertEqual(self.hw.apply(MINE), [], "what holds is written again")

    def test_moved_by_something_else_is_drift(self):
        self.hw.apply(MINE)
        self.m.temp = 3
        self.assertEqual(self.hw.drift(MINE),
                         {"cpu_temp_offset_c": {"desired": 10, "actual": 3}})
        self.assertEqual(self.hw.drift({**MINE, "cpu_temp_limit_system": True}), {})

    def test_switching_back_releases_once(self):
        self.hw.apply(MINE)
        self.hw.apply({"cpu_temp_limit_system": True}, previous=MINE)
        self.assertEqual(self.m.log, [("temp", 10), ("release temp",)])
        self.m.temp = 7                                  # someone else's, now
        self.hw.apply({"cpu_temp_limit_system": True})   # a boot: nothing released
        self.assertEqual(self.m.temp, 7)

    def test_a_mode_change_writes_it_again(self):
        self.hw.apply(MINE)
        self.m.log.clear()
        self.hw.apply({**MINE, "native_mode": "fast"})
        self.assertEqual(self.m.log, [("mode", "fast"), ("temp", 10)])

    def test_status_gives_the_machines_description(self):
        st = power.status(self.m, MINE)["cpu_temp_limit"]
        self.assertTrue(st["supported"])
        self.assertFalse(st["system"])
        self.assertEqual(st["spec"]["label"], "Throttle offset")
        self.assertEqual((st["spec"]["min_c"], st["spec"]["max_c"]), (1, 63))
        self.assertEqual(power.carried(MINE), MINE)

    def test_without_it_its_unsupported_and_left_out(self):
        bare = StubPower()
        machine.pin(detected(bare))
        st = power.status(bare, {})["cpu_temp_limit"]
        self.assertFalse(st["supported"])
        self.assertIsNone(st.get("spec"))
        self.assertEqual(Hardware().apply(MINE), [])
        self.assertEqual(bare.log, [])


class Presets(Base):

    def test_a_preset_carries_it(self):
        prof, p = presets.save(self.m, {}, "Cool", "quiet", cpu_temp_offset_c=12)
        self.assertEqual(p.cpu_temp_offset_c, 12)
        got = presets.settings_for(self.m, p)
        self.assertIs(got["cpu_temp_limit_system"], False)
        self.assertEqual(got["cpu_temp_offset_c"], 12)
        self.assertIn("Throttle offset 12 °C", presets.summary(self.m, p))

    def test_one_outside_the_machines_range_isnt_saved(self):
        for bad in (0, 64, "hot", [5]):
            with self.assertRaises(presets.PresetError) as e:
                presets.save(self.m, {}, "Bad", "quiet", cpu_temp_offset_c=bad)
            self.assertIn("Throttle offset", str(e.exception))

    def test_a_builtin_leaves_it_to_the_system(self):
        p = presets.find(self.m, {}, "fast")
        self.assertIs(presets.settings_for(self.m, p)["cpu_temp_limit_system"], True)
        _, mine_ = presets.save(self.m, {}, "Mine", "quiet")
        self.assertIn("Throttle offset: system", presets.summary(self.m, mine_))

    def test_applying_puts_it_in_force_and_the_builtin_takes_it_back(self):
        self.profile = {presets.KEY: [mine(cpu_temp_offset_c=8)]}
        out = self.d.presets.apply("user-cool")
        self.assertTrue(out["ok"], out)
        self.assertEqual(self.m.temp, 8)
        out = self.d.presets.apply("fast")
        self.assertTrue(out["ok"], out)
        self.assertIsNone(self.m.temp)
        self.assertIs(self.profile["cpu_temp_limit_system"], True)

    def test_a_machine_without_it_refuses_one(self):
        bare = StubPower()
        with self.assertRaises(presets.PresetError):
            presets.save(bare, {}, "Bad", "quiet", cpu_temp_offset_c=10)
