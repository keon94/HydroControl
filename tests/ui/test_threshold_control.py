# SPDX-License-Identifier: MIT
"""The charge threshold control, and the three things it must say.

This file previously asserted the opposite: that there was no control,
because the threshold was believed inert. That belief came from only ever
testing the default of 80, where it genuinely does nothing -- the voltage
ceiling terminates the charge near a reported 77% and the threshold is never
reached.

Set to 60, charging stopped at 3.93 V/cell. Raised back to 80, it restarted
within 30 s. The control works, and it was removed on a conclusion drawn
from a single untested setting.

Putting a plain slider back would mislead differently, so the card has to
carry three facts:

  1. above ~75 it does nothing, and that is the design rather than a fault
  2. the number set will not match where charging stops
  3. the reported percentage keeps climbing after the current is zero
"""

import unittest

# The card's three facts are held on its text by tests/ui/test_page_wording.py
# (ChargeThresholdWording); what stays here is that it writes the engine's key.


class WritePathTest(unittest.TestCase):
    """The card's key is the one the engine reads and writes."""

    def test_the_key_is_the_engines(self):
        from engine.core import hardware
        self.assertEqual(hardware.CHARGE_LIMIT_KEY, "charge_threshold")

    def test_apply_still_writes_it(self):
        import inspect
        from engine.core import hardware
        self.assertIn("CHARGE_LIMIT_KEY",
                      inspect.getsource(hardware.Hardware.apply))

    def test_read_state_still_reports_it(self):
        import inspect
        from engine.core import hardware
        self.assertIn("CHARGE_LIMIT_KEY",
                      inspect.getsource(hardware.Hardware.read_state))


if __name__ == "__main__":
    unittest.main()
