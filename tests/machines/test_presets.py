# SPDX-License-Identifier: MIT
"""Presets: named power settings from a variant's defaults.

The engine holds no numbers of its own. A preset comes from `defaults.presets`
in config/, and only on a machine whose class offers power limits -- none
does today, so on every real machine the list is empty. These use the G1's
recorded presets, on a stand-in machine that claims the capability.
"""

import unittest

from tests.engine.stub_machine import NoModes
from vendors import loader
from vendors.models import VariantData
from vendors.protocols import MachineProtocol

from hydroc.performance import presets


def _recorded() -> dict:
    for v in loader.load().variants.values():
        table = (v.data.get("defaults") or {}).get("presets")
        if table:
            return {"defaults": {"presets": table}}
    raise AssertionError("no variant in config/ records presets")


class WithPowerLimits(MachineProtocol):
    CAPABILITIES = frozenset({"power_limits"})

    def __init__(self, data=None):
        super().__init__(VariantData("stub/machine/power", "Power Machine",
                                     {}, data if data is not None else _recorded()))


M = WithPowerLimits()
TABLE = M.data.data["defaults"]["presets"]


class AvailabilityTest(unittest.TestCase):

    def test_none_without_the_capability(self):
        self.assertEqual(presets.available(NoModes()), [])
        self.assertEqual(presets.available(None), [])
        self.assertEqual(presets.describe(NoModes()), [])

    def test_from_the_variants_defaults_in_their_order(self):
        self.assertEqual([p.id for p in presets.available(M)], list(TABLE))

    def test_settings_are_profile_keys(self):
        first = presets.available(M)[0]
        src = TABLE[first.id]
        self.assertEqual(first.settings, {"cpu_pl1": src["pl1"], "cpu_pl2": src["pl2"],
                                          "cpu_pl4": src["pl4"],
                                          "gpu_ctgp_offset": src["gpu_ctgp_offset"]})

    def test_no_defaults_means_no_presets(self):
        self.assertEqual(presets.available(WithPowerLimits({})), [])


class MatchTest(unittest.TestCase):

    def test_exact_state_matches_its_preset(self):
        for p in presets.available(M):
            self.assertEqual(presets.match(M, dict(p.settings)), p.id)

    def test_extra_state_keys_do_not_prevent_a_match(self):
        p = presets.available(M)[0]
        self.assertEqual(presets.match(M, dict(p.settings, fn_lock=False)), p.id)

    def test_one_differing_value_is_custom(self):
        p = presets.available(M)[0]
        state = dict(p.settings, cpu_pl1=p.settings["cpu_pl1"] + 1)
        self.assertEqual(presets.match(M, state), presets.CUSTOM)

    def test_partially_applied_preset_is_custom_not_a_lie(self):
        state = dict(presets.available(M)[-1].settings)
        del state["cpu_pl4"]
        self.assertEqual(presets.match(M, state), presets.CUSTOM)

    def test_empty_state_is_custom(self):
        self.assertEqual(presets.match(M, {}), presets.CUSTOM)


class CycleTest(unittest.TestCase):

    def test_cycle_advances_and_wraps(self):
        ids = [p.id for p in presets.available(M)]
        seen = [ids[0]]
        for _ in range(len(ids) - 1):
            seen.append(presets.next_in_cycle(M, seen[-1]))
        self.assertEqual(seen, ids)
        self.assertEqual(presets.next_in_cycle(M, seen[-1]), ids[0])

    def test_unrecognised_state_restarts_the_cycle(self):
        first = presets.available(M)[0].id
        self.assertEqual(presets.next_in_cycle(M, presets.CUSTOM), first)
        self.assertEqual(presets.next_in_cycle(M, "nonsense"), first)

    def test_no_presets_no_cycle(self):
        self.assertIsNone(presets.next_in_cycle(NoModes(), "x"))

    def test_settings_for_returns_a_copy(self):
        p = presets.available(M)[0]
        a = presets.settings_for(M, p.id)
        a["cpu_pl1"] = 999
        self.assertNotEqual(presets.settings_for(M, p.id)["cpu_pl1"], 999)

    def test_unknown_preset_has_no_settings(self):
        self.assertIsNone(presets.settings_for(M, "nonsense"))


if __name__ == "__main__":
    unittest.main()
