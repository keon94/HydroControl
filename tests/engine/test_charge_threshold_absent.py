# SPDX-License-Identifier: MIT
"""A feature the hardware does not have is not a failed write.

The driver creates charge_control_end_threshold only when the machine's
descriptor claims BATTERY_CHARGE_LIMIT, and the G2's doesn't
(patches/brands/eluktronics/hydroc-16-g2.h), so the attribute can be missing
while a saved profile still carries charge_threshold. apply()
must skip it rather than reporting a failed write on every boot -- noise that
would train people to ignore the change log.
"""

import os
import tempfile
import unittest
from unittest import mock

from hydroc.core import hardware
from hydroc.core.hardware import Hardware


class _EC:
    def has_double_pl4(self):
        return True

    def quantize_power_limit(self, which, watts):
        return int(watts)


class _Stub:
    """Enough of Hardware for apply() to run without touching hardware."""

    ec = _EC()

    def __init__(self, actual):
        self._actual = actual

    def read_state(self):
        return dict(self._actual)

    def driver_bound(self):
        return True

    def normalize(self, desired):
        return dict(desired)


class ThresholdAbsentTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        p = mock.patch.object(hardware, "BAT", self.tmp.name)
        p.start()
        self.addCleanup(p.stop)

    def _apply(self, desired, actual):
        return Hardware.apply(_Stub(actual), desired, dry_run=True)

    def test_absent_attribute_produces_no_change_at_all(self):
        changes = self._apply({"charge_threshold": 80},
                              {"charge_threshold": None})
        self.assertEqual(
            [c for c in changes if c.setting == "charge_threshold"], [],
            "reported a change for a feature the driver does not expose")

    def test_absent_attribute_produces_no_failure(self):
        changes = self._apply({"charge_threshold": 80},
                              {"charge_threshold": None})
        self.assertTrue(all(c.ok for c in changes),
                        "absent hardware was reported as a failed write")

    def test_present_attribute_still_applies(self):
        # If a future firmware or chassis does enforce it, nothing here blocks
        # the write -- the guard keys on the attribute existing, not on a model.
        path = os.path.join(self.tmp.name, "charge_control_end_threshold")
        with open(path, "w") as fh:
            fh.write("100")
        changes = self._apply({"charge_threshold": 80},
                              {"charge_threshold": 100})
        self.assertEqual(
            [c.setting for c in changes if c.setting == "charge_threshold"],
            ["charge_threshold"])

    def test_matching_value_is_not_rewritten(self):
        path = os.path.join(self.tmp.name, "charge_control_end_threshold")
        with open(path, "w") as fh:
            fh.write("80")
        changes = self._apply({"charge_threshold": 80},
                              {"charge_threshold": 80})
        self.assertEqual(
            [c for c in changes if c.setting == "charge_threshold"], [])

    # drift() has to agree with apply(). It did not: apply() skipped the absent
    # attribute, drift() still compared the saved 80 against None, and the UI
    # showed a banner on every boot with no control left to clear it.

    def _drift(self, desired, actual):
        return Hardware.drift(_Stub(actual), desired, actual)

    def test_absent_attribute_is_not_drift(self):
        self.assertNotIn("charge_threshold",
                         self._drift({"charge_threshold": 80},
                                     {"charge_threshold": None}))

    def test_absent_attribute_hides_nothing_else(self):
        d = self._drift({"charge_threshold": 80, "charge_profile": "balanced"},
                        {"charge_threshold": None, "charge_profile": "stationary"})
        self.assertEqual(list(d), ["charge_profile"])

    def test_present_attribute_still_drifts(self):
        path = os.path.join(self.tmp.name, "charge_control_end_threshold")
        with open(path, "w") as fh:
            fh.write("100")
        self.assertEqual(
            self._drift({"charge_threshold": 80}, {"charge_threshold": 100}),
            {"charge_threshold": {"desired": 80, "actual": 100}})


if __name__ == "__main__":
    unittest.main()
