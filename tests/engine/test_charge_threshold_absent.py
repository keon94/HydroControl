# SPDX-License-Identifier: MIT
"""A feature the hardware does not have is not a failed write.

The driver creates charge_control_end_threshold only when the machine's
descriptor claims BATTERY_CHARGE_LIMIT, and the G2's doesn't, so the
attribute can be missing while a saved profile still carries
charge_threshold. apply() must skip it rather than reporting a failed write
on every boot -- noise that would train people to ignore the change log --
and drift() must agree with it.

Driven through a faked G2 (tests/machines/fake_machine.py), so the engine,
the machine's class and the driver adapter all run for real.
"""

import unittest

from engine.core import machine
from engine.core.hardware import Hardware
from tests.machines.fake_machine import FakeMachine

THRESHOLD = "BAT0/charge_control_end_threshold"


class ThresholdAbsentTest(unittest.TestCase):

    def setUp(self):
        machine.pin(None)
        self.addCleanup(machine.pin, machine.UNIDENTIFIED)
        self.fake = FakeMachine(driver=True).start()
        self.addCleanup(self.fake.stop)

    def threshold(self, value: int) -> None:
        with open(self.fake.sys_path(THRESHOLD), "w") as fh:
            fh.write(f"{value}\n")

    def apply(self, desired):
        return Hardware().apply(desired, dry_run=True)

    def drift(self, desired):
        hw = Hardware()
        return hw.drift(desired, hw.read_state())

    def test_absent_attribute_is_not_in_the_state(self):
        self.assertNotIn("charge_threshold", Hardware().read_state())

    def test_absent_attribute_produces_no_change_at_all(self):
        self.assertEqual([c for c in self.apply({"charge_threshold": 80})
                          if c.setting == "charge_threshold"], [])

    def test_absent_attribute_produces_no_failure(self):
        self.assertTrue(all(c.ok for c in self.apply({"charge_threshold": 80})))

    def test_present_attribute_still_applies(self):
        # Keyed on the attribute existing, not on a model.
        self.threshold(100)
        self.assertEqual([c.setting for c in self.apply({"charge_threshold": 80})],
                         ["charge_threshold"])

    def test_matching_value_is_not_rewritten(self):
        self.threshold(80)
        self.assertEqual(self.apply({"charge_threshold": 80}), [])

    def test_absent_attribute_is_not_drift(self):
        self.assertNotIn("charge_threshold", self.drift({"charge_threshold": 80}))

    def test_absent_attribute_hides_nothing_else(self):
        d = self.drift({"charge_threshold": 80, "fn_lock": True})
        self.assertEqual(list(d), ["fn_lock"])

    def test_a_withheld_charge_mode_is_not_drift(self):
        # The G2 withholds its charge modes (every one charges to full), so a
        # saved one is neither written nor reported.
        self.assertEqual(self.drift({"charge_profile": "stationary"}), {})
        self.assertEqual(self.apply({"charge_profile": "stationary"}), [])

    def test_the_doctor_passes_withheld_charge_modes(self):
        # Withheld is as measured, not broken, and the driver is bound.
        from engine.support.health import Diagnosis
        doc = Diagnosis(None)
        doc._charge_modes(False)
        row = doc._out[-1]
        self.assertTrue(row["ok"])
        self.assertEqual(row["detail"], "not on this machine")
        self.assertIn("charges to full", row["remedy"])
        self.assertNotIn("not being bound", row["remedy"])

    def test_present_attribute_still_drifts(self):
        self.threshold(100)
        self.assertEqual(self.drift({"charge_threshold": 80}),
                         {"charge_threshold": {"desired": 80, "actual": 100}})


if __name__ == "__main__":
    unittest.main()
