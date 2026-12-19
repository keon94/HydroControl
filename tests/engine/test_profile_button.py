# SPDX-License-Identifier: MIT
"""The profile button listens for the key the machine's driver names.

The engine holds no device name and no key code: both come from the driver
adapter (DriverAdapter.profile_button), so a machine whose driver has no
button, or whose driver isn't loaded, says so instead of listening for
another chassis's key.
"""

import unittest
from unittest import mock

from engine.core import machine
from engine.performance import button
from vendors.models import InputKey


class _Driver:
    module = "some-driver"

    def __init__(self, key):
        self.key = key

    def profile_button(self):
        return self.key


class ProfileButtonTest(unittest.TestCase):

    def run_with(self, drv, device=None):
        b = button.ProfileButton(lambda: None)
        with mock.patch.object(machine, "driver", return_value=drv), \
             mock.patch.object(button, "find_device", return_value=device) as fd:
            b.run()
        return b.status(), fd

    def test_no_driver_no_button(self):
        st, fd = self.run_with(None)
        self.assertFalse(st["listening"])
        self.assertIn("no profile button", st["error"])
        fd.assert_not_called()

    def test_a_driver_without_one(self):
        st, _ = self.run_with(_Driver(None))
        self.assertIn("no profile button", st["error"])

    def test_the_drivers_device_is_looked_up(self):
        st, fd = self.run_with(_Driver(InputKey("Some hotkeys", 191)))
        fd.assert_called_once_with("Some hotkeys")
        self.assertIn('"Some hotkeys" not found', st["error"])
        self.assertIn("some-driver", st["error"])


if __name__ == "__main__":
    unittest.main()
