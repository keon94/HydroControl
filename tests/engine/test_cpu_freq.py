# SPDX-License-Identifier: MIT
"""The CPU's frequency range as a group (hardware.GROUP["cpu_freq"]) and a
part of presets: the system's until the user takes it, written and read
back through cpufreq, drift when something else moves it, released once on
the switch back, and carried by a preset per cooling."""

import tempfile
from dataclasses import replace
from unittest import mock

from hydroc import server
from hydroc.core import machine
from hydroc.core.hardware import Hardware
from hydroc.performance import power, presets
from tests.engine.stub_machine import StubPower, detected
from tests.engine.test_presets import ServerStub, mine
from tests.machines.fake_cpufreq import make_policies, read_policy
from vendors.generic.cpufreq import CpuFreq

FREQ = {"min": 1500, "max": 4000}
MINE = {"cpu_freq_system": False, "cpu_freq_mhz": FREQ}


def with_freq(m: StubPower) -> tuple[StubPower, str]:
    """`m` with cpufreq under a temporary root: two policies, 1.2-5 GHz."""
    root = tempfile.mkdtemp()
    make_policies(root, [(1200000, 5000000), (1200000, 5000000)])
    m.data = replace(m.data, kernel=(CpuFreq(root=root),))
    return m, root


class Base(ServerStub):

    def setUp(self):
        super().setUp()
        self.m, self.root = with_freq(self.m)
        machine.pin(detected(self.m))
        self.hw = Hardware()

    def held(self, n: int = 0) -> tuple[int, int]:
        return read_policy(self.root, n)[2:]


class Group(Base):

    def test_its_the_systems_until_taken(self):
        self.assertEqual(self.hw.apply({"cpu_freq_mhz": FREQ}), [])
        self.assertEqual(self.held(), (1200000, 5000000))

    def test_taken_it_is_written_and_reads_back(self):
        changes = self.hw.apply(MINE)
        self.assertEqual([(c.setting, c.ok) for c in changes], [("cpu_freq_mhz", True)])
        self.assertEqual(self.held(1), (1500000, 4000000))
        self.assertEqual(self.hw.read_state()["cpu_freq_mhz"], FREQ)
        self.assertEqual(self.hw.apply(MINE), [], "what holds is written again")

    def test_moved_by_something_else_is_drift(self):
        self.hw.apply(MINE)
        self.m.set_cpu_freq({"min": 1500, "max": 3000})
        self.assertEqual(self.hw.drift(MINE)["cpu_freq_mhz"]["actual"], {"min": 1500, "max": 3000})
        self.assertEqual(self.hw.drift({**MINE, "cpu_freq_system": True}), {})

    def test_switching_back_releases_once(self):
        self.hw.apply(MINE)
        self.hw.apply({"cpu_freq_system": True}, previous=MINE)
        self.assertEqual(self.held(), (1200000, 5000000))
        self.m.set_cpu_freq(FREQ)                       # someone else's, now
        self.hw.apply({"cpu_freq_system": True})       # a boot: nothing released
        self.assertEqual(self.held(), (1500000, 4000000))

    def test_out_of_range_is_a_failed_change(self):
        (c,) = self.hw.apply({**MINE, "cpu_freq_mhz": {"min": 100, "max": 4000}})
        self.assertFalse(c.ok)
        self.assertIn("nothing was written", c.error)
        self.assertEqual(self.held(), (1200000, 5000000))

    def test_status_gives_the_range(self):
        st = power.status(self.m, MINE)["cpu_freq"]
        self.assertTrue(st["supported"])
        self.assertFalse(st["system"])
        self.assertEqual(st["spec"], {"min_mhz": 1200, "max_mhz": 5000})
        self.assertEqual(power.carried(MINE), MINE)

    def test_without_cpufreq_its_unsupported_and_left_out(self):
        bare = StubPower()
        machine.pin(detected(bare))
        self.assertFalse(power.status(bare, {})["cpu_freq"]["supported"])
        self.assertEqual(Hardware().apply(MINE), [])


class Presets(Base):

    def test_a_preset_carries_a_range_per_cooling(self):
        prof, p = presets.save(self.m, {}, "Cool", "quiet", cpu_freq_mhz=FREQ,
                               coolings=["air", "water"],
                               variants={"air": {"cpu_freq_mhz": FREQ},
                                         "water": {}})
        self.assertEqual(p.cpu_freq_mhz, FREQ)
        self.assertIsNone(presets.find(self.m, prof, p.id, "water").cpu_freq_mhz)
        self.assertEqual(presets.settings_for(self.m, p)["cpu_freq_mhz"], FREQ)
        self.assertIn("CPU clock 1.5-4.0 GHz", presets.summary(self.m, p))
        water = presets.find(self.m, prof, p.id, "water")
        self.assertIs(presets.settings_for(self.m, water)["cpu_freq_system"], True)

    def test_a_range_the_cpu_cant_hold_isnt_saved(self):
        for bad in ({"min": 1000, "max": 4000}, {"min": 4000, "max": 2000},
                    {"max": 4000}, [1500, 4000], {"min": "fast", "max": 4000}):
            with self.assertRaises(presets.PresetError):
                presets.save(self.m, {}, "Bad", "quiet", cpu_freq_mhz=bad)

    def test_a_builtin_leaves_it_to_the_system(self):
        p = presets.find(self.m, {}, "fast")
        self.assertIs(presets.settings_for(self.m, p)["cpu_freq_system"], True)
        _, mine_ = presets.save(self.m, {}, "Mine", "quiet")
        self.assertIn("CPU clock: system", presets.summary(self.m, mine_))

    def test_applying_puts_it_in_force_and_the_builtin_takes_it_back(self):
        self.profile = {presets.KEY: [mine(cpu_freq_mhz=FREQ)]}
        out = server.apply_preset("user-cool")
        self.assertTrue(out["ok"], out)
        self.assertEqual(self.held(), (1500000, 4000000))
        self.assertEqual(out["applied"], "user-cool")
        out = server.apply_preset("fast")
        self.assertTrue(out["ok"], out)
        self.assertEqual(self.held(), (1200000, 5000000))
        self.assertIs(self.profile["cpu_freq_system"], True)

    def test_a_range_moved_by_hand_is_custom(self):
        self.profile = {presets.KEY: [mine(cpu_freq_mhz=FREQ)]}
        server.apply_preset("user-cool")
        prof = {**self.profile, "cpu_freq_mhz": {"min": 1500, "max": 3500}}
        state = self.hw.read_state()
        self.assertEqual(presets.match(self.m, prof, state), presets.CUSTOM)

    def test_saving_whats_in_force_takes_the_range(self):
        self.profile = {**MINE, "native_mode": "quiet"}
        with mock.patch.object(server, "cooling_now", return_value="air"):
            out, code = server.edit_presets("save", {"name": "Held"})
        self.assertEqual(code, 200, out)
        saved = self.profile[presets.KEY][0]
        self.assertEqual(saved["cooling"]["air"]["cpu_freq_mhz"], FREQ)
