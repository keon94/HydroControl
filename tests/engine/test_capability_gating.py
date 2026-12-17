# SPDX-License-Identifier: MIT
"""What Hardware does with the machine's capabilities: only those, quietly.

A setting belongs to a capability (hardware.FEATURE_KEYS). On a machine
without it -- and today that's every capability but "modes", on every
machine -- the setting is dropped, not attempted, and not reported as drift
a write could never clear. A saved profile still carries the G1's keys (the
built-in default has PL1 75 W), so this is the common case, not an edge.
"""

import unittest
from unittest import mock

from hydroc.core import hardware, machine
from hydroc.core.hardware import Hardware
from hydroc.fans.state import FanState
from hydroc.performance import tools
from tests.engine.stub_machine import NoModes, StubMachine, detected


class _Stub:
    """Enough of Hardware for apply() and drift() without reading hardware."""

    def __init__(self, actual):
        self._actual = actual
        self.fan_state = FanState()
        self.tools = tools.ToolRuns()

    def read_state(self):
        return dict(self._actual)

    def normalize(self, desired):
        return Hardware.normalize(self, desired)


G1_PROFILE = {"custom_profile": True, "cpu_pl1": 75, "cpu_pl2": 75,
              "cpu_pl4": 124, "cpu_tcc_enable": True, "cpu_tcc_offset": 10,
              "fan_mode": "auto", "native_mode": None, "fan_boost": False}
ACTUAL = {"custom_profile": True, "cpu_pl1": 0, "cpu_pl2": 0, "cpu_pl4": 0,
          "fan_mode": "auto", "native_mode": "even", "fan_boost": False}


class Pinned(unittest.TestCase):

    def pin(self, m):
        machine.pin(detected(m))
        self.addCleanup(machine.pin, machine.UNIDENTIFIED)
        return m


class ModesTest(Pinned):

    def setUp(self):
        self.m = self.pin(StubMachine())

    def test_apply_writes_only_the_mode(self):
        changes = Hardware.apply(_Stub(ACTUAL), dict(G1_PROFILE, native_mode="fast"))
        self.assertEqual([c.setting for c in changes], ["native_mode"])
        self.assertTrue(changes[0].ok)
        self.assertEqual(self.m.applied, ["fast"])

    def test_the_current_mode_is_not_reapplied(self):
        self.assertEqual(Hardware.apply(_Stub(ACTUAL), {"native_mode": "even"}), [])
        self.assertEqual(self.m.applied, [])

    def test_a_refusal_is_a_failed_change_not_an_exception(self):
        self.m.fail = "the firmware did not take it"
        changes = Hardware.apply(_Stub(ACTUAL), {"native_mode": "quiet"})
        self.assertEqual([(c.setting, c.ok) for c in changes],
                         [("native_mode", False)])
        self.assertIn("did not take it", changes[0].error)

    def test_g1_keys_alone_write_nothing(self):
        stub = _Stub(ACTUAL)
        self.assertEqual(Hardware.apply(stub, dict(G1_PROFILE)), [])
        self.assertEqual(self.m.applied, [])

    def test_g1_keys_are_not_drift(self):
        self.assertEqual(Hardware.drift(_Stub(ACTUAL), G1_PROFILE, ACTUAL), {})

    def test_read_state_reports_the_mode_and_nothing_g1(self):
        with mock.patch.object(hardware.gpumode, "status", return_value={}):
            state = Hardware().read_state()
        self.assertEqual(state["native_mode"], "even")
        for k in ("cpu_pl1", "cpu_tcc_enable", "cpu_tcc_offset", "cpu_tcc_applied",
                  "cpu_tjmax", "fan_boost", "fan_mode", "custom_profile",
                  "charge_cycles"):
            self.assertNotIn(k, state)

    def test_only_the_mode_is_supported(self):
        self.assertEqual(
            hardware.unsupported_keys(self.m),
            frozenset(k for cap, keys in hardware.FEATURE_KEYS.items()
                      if cap != "modes" for k in keys))


class NoCapabilityTest(Pinned):

    def test_unidentified_drops_every_capability_key(self):
        keys = {k for keys in hardware.FEATURE_KEYS.values() for k in keys}
        self.assertEqual(hardware.unsupported_keys(None), keys)
        self.assertEqual(hardware.unsupported_keys(self.pin(NoModes())), keys)

    def test_a_mode_is_not_attempted(self):
        self.pin(NoModes())
        self.assertEqual(Hardware.apply(_Stub(ACTUAL), {"native_mode": "fast"}), [])


class UnexposedAttributeTest(unittest.TestCase):
    """The G2 driver entry claims no touchpad toggle or USB powershare, and
    an older saved profile sets both. A missing attribute must be neither a
    failed write on every apply nor drift that never clears. Driven through
    a faked G2, so the class and the driver adapter run for real."""

    PROFILE = {"fn_lock": True, "touchpad_toggle_enable": True,
               "usb_powershare_high": False, "cpu_pl1": 50}

    def setUp(self):
        from tests.machines.fake_machine import FakeMachine
        machine.pin(None)
        self.addCleanup(machine.pin, machine.UNIDENTIFIED)
        self.fake = FakeMachine(driver=True).start()
        self.addCleanup(self.fake.stop)

    def test_only_what_the_driver_has_is_in_the_state(self):
        state = Hardware().read_state()
        self.assertIn("fn_lock", state)
        for k in ("touchpad_toggle_enable", "usb_powershare_high", "cpu_pl1"):
            self.assertNotIn(k, state)

    def test_apply_does_not_try_them(self):
        changes = Hardware().apply(dict(self.PROFILE))
        self.assertEqual([(c.setting, c.ok) for c in changes], [("fn_lock", True)])
        with open(self.fake.sys_path("INOU0000:00/fn_lock")) as fh:
            self.assertEqual(fh.read().strip(), "1")

    def test_they_are_not_drift(self):
        hw = Hardware()
        self.assertEqual(list(hw.drift(dict(self.PROFILE), hw.read_state())),
                         ["fn_lock"])

    def test_an_unbound_driver_is_said_once(self):
        import os
        os.unlink(self.fake.sys_path("INOU0000:00/driver"))
        changes = Hardware().apply(dict(self.PROFILE))
        self.assertEqual(len(changes), 1)
        self.assertFalse(changes[0].ok)
        self.assertIn("fn_lock", changes[0].error)

    def test_nothing_is_said_when_nothing_of_the_drivers_was_asked(self):
        import os
        os.unlink(self.fake.sys_path("INOU0000:00/driver"))
        self.assertEqual(Hardware().apply({"gpu_ctgp_offset": 0}), [])


if __name__ == "__main__":
    unittest.main()
