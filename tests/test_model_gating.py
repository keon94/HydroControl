# SPDX-License-Identifier: MIT
"""What Hardware does differently on a G2: less, and quietly.

The G2's EC is read-only to this code until each control is measured on one;
so far that is the performance mode in 0x0751 and nothing else.
A saved profile still carries G1 keys -- the built-in default has PL1 75 W --
so those keys must be dropped, not attempted, and not reported as drift a
write could never clear.
"""

import unittest
from unittest import mock

from hydroc import hardware, model
from hydroc.hardware import Hardware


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
G2_ACTUAL = {"custom_profile": True, "cpu_pl1": 0, "cpu_pl2": 0, "cpu_pl4": 0,
             "fan_mode": "auto", "native_mode": None, "fan_boost": False}


class G2Test(unittest.TestCase):

    def setUp(self):
        model.pin(model.G2)
        self.addCleanup(model.pin, model.G1)

    def test_apply_writes_only_the_mode(self):
        stub = _Stub(G2_ACTUAL)
        with mock.patch.object(hardware.nativemode, "apply") as nm, \
             mock.patch.object(hardware.fancurve, "disable") as fd:
            changes = Hardware.apply(stub, dict(G1_PROFILE, native_mode="beast"))
        self.assertEqual([c.setting for c in changes], ["native_mode"])
        for name in ("set_custom_profile", "set_power_limit", "set_tcc_offset"):
            getattr(stub.ec, name).assert_not_called()
        nm.assert_called_once_with(stub.ec, "beast", boost=False)
        fd.assert_not_called()

    def test_g1_keys_alone_write_nothing(self):
        stub = _Stub(G2_ACTUAL)
        with mock.patch.object(hardware.nativemode, "apply") as nm:
            changes = Hardware.apply(stub, dict(G1_PROFILE))
        self.assertEqual(changes, [])
        nm.assert_not_called()

    def test_driver_backed_settings_still_apply(self):
        stub = _Stub({"fn_lock": False})
        with mock.patch.object(hardware, "_write", return_value="") as w:
            changes = Hardware.apply(stub, {"fn_lock": True, "cpu_pl1": 75})
        self.assertEqual([c.setting for c in changes], ["fn_lock"])
        w.assert_called_once()

    def test_g1_keys_are_not_drift(self):
        stub = _Stub(G2_ACTUAL)
        self.assertEqual(Hardware.drift(stub, G1_PROFILE, G2_ACTUAL), {})

    def test_the_tcc_offset_is_not_read(self):
        hw = Hardware.__new__(Hardware)
        hw.ec = mock.MagicMock()
        with mock.patch.object(hardware.EC, "available",
                               return_value=(True, "")), \
             mock.patch.object(hardware.gpumode, "status", return_value={}), \
             mock.patch.object(hardware.nativemode, "current",
                               return_value={"custom_latched": False,
                                             "mode": "balanced",
                                             "boost": False}), \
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
        applied.assert_not_called()
        for k in ("cpu_tcc_enable", "cpu_tcc_offset", "cpu_tcc_applied",
                  "cpu_tjmax"):
            self.assertNotIn(k, state)
        # The mode is reported, but not the G1 latch or fan boost: the G2
        # boots with 0x0727 = 0x40 at times, which a G1 reading would call
        # "Custom", and boost is not measured on it.
        self.assertEqual(state["native_mode"], "balanced")
        for k in ("fan_boost", "custom_profile"):
            self.assertNotIn(k, state)
        # The live limits are reported as read.
        self.assertIn("cpu_pl1_live", state)


class G1Test(unittest.TestCase):
    """The same profile on a G1 is acted on exactly as before."""

    def test_apply_still_writes(self):
        stub = _Stub({"custom_profile": False, "cpu_pl1": 60,
                      "cpu_tcc_enable": False, "cpu_tcc_offset": 0})
        Hardware.apply(stub, {"custom_profile": True, "cpu_pl1": 75,
                              "cpu_tcc_enable": True, "cpu_tcc_offset": 10})
        stub.ec.set_custom_profile.assert_called_once_with(True)
        stub.ec.set_power_limit.assert_called_once_with("pl1", 75)
        stub.ec.set_tcc_offset.assert_called_once_with(True, 10)

    def test_unsupported_keys_is_empty(self):
        self.assertEqual(hardware.unsupported_keys(model.G1), frozenset())

    def test_every_g1_ec_feature_has_its_keys_listed(self):
        self.assertEqual(set(hardware.FEATURE_KEYS) - {"rgb_reactive"},
                         set(model.EC_FEATURES) - {"rgb_reactive"})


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
