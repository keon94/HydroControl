# SPDX-License-Identifier: MIT
"""Battery lighting: dim on unplug, give back exactly what was there on plug-in.

Rules pinned here: "keep" touches nothing; the keyboard level before dimming
is what comes back, even through a dim -> off switch on battery; a level the
user chose on battery is not undone; USB-C counts as external power; and the
boot-time lightbar apply does not relight a bar battery lighting switched off.
"""

import os
import tempfile
import unittest

from engine.battery import dimming as bl


class FakeHW:
    def __init__(self, level=34):
        self.level = level
        self.lightbar_calls = []

    def get(self):
        return self.level

    def set(self, n):
        self.level = n

    def lightbar(self, profile):
        self.lightbar_calls.append({k: profile.get(k) for k in ("lightbar_mode", "lightbar_brightness")})
        return {"ok": True}


class ReconcileTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.hw = FakeHW()
        self.b = bl.BatteryLighting(self.hw.get, self.hw.set, self.hw.lightbar,
                                    os.path.join(self.tmp.name, "st.json"))
        self.profile = {"lightbar_mode": "static", "lightbar_brightness": 100}

    def tearDown(self):
        self.tmp.cleanup()

    def run_(self, mode, on_battery):
        return self.b.reconcile({**self.profile, bl.KEY: mode}, on_battery)

    def test_keep_touches_nothing(self):
        self.assertFalse(self.run_("keep", True)["changed"])
        self.assertEqual((self.hw.level, self.hw.lightbar_calls), (34, []))

    def test_off_on_battery_then_restore_on_ac(self):
        self.run_("off", True)
        self.assertEqual(self.hw.level, 0)
        self.assertEqual(self.hw.lightbar_calls[-1]["lightbar_mode"], "off")
        self.run_("off", False)
        self.assertEqual(self.hw.level, 34)
        self.assertEqual(self.hw.lightbar_calls[-1], {"lightbar_mode": "static", "lightbar_brightness": 100})

    def test_dim_caps_and_never_brightens(self):
        self.run_("dim", True)
        self.assertEqual(self.hw.level, bl.DIM_KEYBOARD)
        self.assertEqual(self.hw.lightbar_calls[-1]["lightbar_brightness"], bl.DIM_LIGHTBAR)
        hw = FakeHW(level=4)
        b = bl.BatteryLighting(hw.get, hw.set, hw.lightbar, os.path.join(self.tmp.name, "b.json"))
        b.reconcile({bl.KEY: "dim"}, True)
        self.assertEqual(hw.level, 4)

    def test_repeat_is_idempotent(self):
        self.run_("off", True)
        calls = len(self.hw.lightbar_calls)
        self.assertFalse(self.run_("off", True)["changed"])
        self.assertEqual(len(self.hw.lightbar_calls), calls)

    def test_dim_then_off_on_battery_keeps_the_original_level(self):
        self.run_("dim", True)
        self.run_("off", True)
        self.run_("off", False)
        self.assertEqual(self.hw.level, 34)

    def test_a_level_the_user_chose_on_battery_is_not_undone(self):
        self.run_("off", True)
        self.hw.level = 20                      # user turned it up while unplugged
        r = self.run_("off", False)
        self.assertEqual(self.hw.level, 20)
        self.assertIn("left at 20", " ".join(r["actions"]))

    def test_unreadable_power_does_nothing(self):
        self.assertFalse(self.run_("off", None)["changed"])
        self.assertEqual(self.hw.level, 34)

    def test_missing_keyboard_still_handles_the_lightbar(self):
        hw = FakeHW(level=None)
        b = bl.BatteryLighting(hw.get, hw.set, hw.lightbar, os.path.join(self.tmp.name, "n.json"))
        b.reconcile({bl.KEY: "off"}, True)
        self.assertIsNone(hw.level)
        self.assertEqual(hw.lightbar_calls[-1]["lightbar_mode"], "off")

    def test_out_of_range_readback_is_not_trusted(self):
        # Measured: this keyboard reads 100 against a settable 0..50.
        hw = FakeHW(level=100)
        b = bl.BatteryLighting(hw.get, hw.set, hw.lightbar, os.path.join(self.tmp.name, "r.json"))
        prof = {bl.KEY: "off", "kb_brightness": 30}
        b.reconcile(prof, True)
        self.assertEqual(hw.level, 0)
        b.reconcile(prof, False)
        self.assertEqual(hw.level, 30)

    def test_out_of_range_with_no_remembered_level_uses_the_fallback(self):
        hw = FakeHW(level=100)
        b = bl.BatteryLighting(hw.get, hw.set, hw.lightbar, os.path.join(self.tmp.name, "f.json"))
        b.reconcile({bl.KEY: "dim"}, True)
        b.reconcile({bl.KEY: "dim"}, False)
        self.assertEqual(hw.level, bl.FALLBACK_KEYBOARD)


class LightbarOverrideTest(unittest.TestCase):

    def test_boot_apply_keeps_the_bar_dark_on_battery(self):
        self.assertEqual(bl.lightbar_override({bl.KEY: "off"}, True), {"lightbar_mode": "off"})

    def test_no_override_on_ac_or_keep(self):
        self.assertIsNone(bl.lightbar_override({bl.KEY: "off"}, False))
        self.assertIsNone(bl.lightbar_override({bl.KEY: "keep"}, True))


if __name__ == "__main__":
    unittest.main()
