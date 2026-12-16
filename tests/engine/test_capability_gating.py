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
from tests.engine.stub_machine import NoModes, StubMachine, detected


class _Stub:
    def __init__(self, actual):
        self._actual = actual
        self.ec = mock.MagicMock()
        self.ec.quantize_power_limit.side_effect = lambda w, x: int(x)

    def read_state(self):
        return dict(self._actual)

    def driver_bound(self):
        return True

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
        stub = _Stub(ACTUAL)
        with mock.patch.object(hardware.fancurve, "disable") as fd:
            changes = Hardware.apply(stub, dict(G1_PROFILE, native_mode="fast"))
        self.assertEqual([c.setting for c in changes], ["native_mode"])
        self.assertTrue(changes[0].ok)
        self.assertEqual(self.m.applied, ["fast"])
        for name in ("set_custom_profile", "set_power_limit", "set_tcc_offset",
                     "write", "update_bits"):
            getattr(stub.ec, name).assert_not_called()
        fd.assert_not_called()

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

    def test_driver_backed_settings_still_apply(self):
        stub = _Stub({"fn_lock": False})
        with mock.patch.object(hardware, "_write", return_value="") as w:
            changes = Hardware.apply(stub, {"fn_lock": True, "cpu_pl1": 75})
        self.assertEqual([c.setting for c in changes], ["fn_lock"])
        w.assert_called_once()

    def test_g1_keys_are_not_drift(self):
        self.assertEqual(Hardware.drift(_Stub(ACTUAL), G1_PROFILE, ACTUAL), {})

    def test_read_state_reports_the_mode_and_nothing_g1(self):
        hw = Hardware.__new__(Hardware)
        hw.ec = mock.MagicMock()
        with mock.patch.object(hardware.EC, "available",
                               return_value=(True, "")), \
             mock.patch.object(hardware.gpumode, "status", return_value={}), \
             mock.patch.object(hardware.fancurve, "is_enabled",
                               return_value=False), \
             mock.patch.object(hardware.fancurve, "is_split",
                               return_value=True), \
             mock.patch.object(hardware.tcc, "applied") as applied:
            hw.ec.get_power_limits.return_value = {
                k: 0 for k in ("pl1_setting", "pl2_setting", "pl4_setting",
                               "double_pl4", "pl1_live", "pl2_live",
                               "pl4_live")}
            state = Hardware.read_state(hw)
        hw.ec.get_tcc_offset.assert_not_called()
        hw.ec.custom_profile_enabled.assert_not_called()
        applied.assert_not_called()
        self.assertEqual(state["native_mode"], "even")
        for k in ("cpu_tcc_enable", "cpu_tcc_offset", "cpu_tcc_applied",
                  "cpu_tjmax", "fan_boost", "custom_profile"):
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


if __name__ == "__main__":
    unittest.main()


class UnexposedAttributeTest(unittest.TestCase):
    """The G2 driver entry claims no touchpad toggle, USB powershare or cTGP,
    and the built-in profile sets all three. A missing attribute must be
    neither a failed write on every apply nor drift that never clears."""

    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        for name in ("fn_lock", "super_key_enable", "ac_auto_boot"):
            open(f"{self.tmp.name}/{name}", "w").close()
        for p in (mock.patch.object(hardware, "PLATFORM", self.tmp.name),
                  mock.patch.object(hardware.Hardware, "driver_bound",
                                    return_value=True)):
            p.start()
            self.addCleanup(p.stop)

    def test_only_the_missing_ones(self):
        self.assertEqual(hardware._unexposed_platform_keys(),
                         {"touchpad_toggle_enable", "usb_powershare_high",
                          "gpu_ctgp_offset"})

    def test_apply_does_not_try_them(self):
        stub = _Stub({"fn_lock": False, "touchpad_toggle_enable": None,
                      "gpu_ctgp_offset": None})
        with mock.patch.object(hardware, "_write", return_value="") as w:
            changes = Hardware.apply(stub, {"fn_lock": True,
                                            "touchpad_toggle_enable": True,
                                            "gpu_ctgp_offset": 0})
        self.assertEqual([c.setting for c in changes], ["fn_lock"])
        w.assert_called_once()

    def test_they_are_not_drift(self):
        actual = {"touchpad_toggle_enable": None, "gpu_ctgp_offset": None,
                  "usb_powershare_high": None}
        self.assertEqual(Hardware.drift(_Stub(actual),
                                        {"touchpad_toggle_enable": True,
                                         "gpu_ctgp_offset": 0,
                                         "usb_powershare_high": False},
                                        actual), {})

    def test_an_unbound_driver_hides_nothing(self):
        # apply() reports "module not loaded" once instead.
        with mock.patch.object(hardware.Hardware, "driver_bound",
                               return_value=False):
            self.assertEqual(hardware._unexposed_platform_keys(), frozenset())
