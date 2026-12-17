# SPDX-License-Identifier: MIT
"""What the machine runs on, from the kernel's power_supply class: the
brick, USB-C that powers it, or battery (hydroc.battery.supplies)."""

import os
import tempfile
import unittest

from hydroc.battery import supplies

BRICK, PORT = "AC0", "ucsi-source-psy-USBC000:002"


def write_supplies(root: str, items: dict[str, dict[str, str]]) -> None:
    """{name: {attribute: value}} as sysfs files under `root`."""
    for name, attrs in items.items():
        os.makedirs(os.path.join(root, name))
        for attr, value in attrs.items():
            with open(os.path.join(root, name, attr), "w") as fh:
                fh.write(value + "\n")


def machine(*, brick: str, port: str, battery: str = "Discharging",
            mouse: str = "Discharging") -> dict[str, dict[str, str]]:
    """The supplies of a machine like the one measured: a brick, a USB-C
    port, its battery, and a wireless mouse's battery."""
    return {BRICK: {"type": "Mains", "online": brick},
            PORT: {"type": "USB", "online": port, "scope": "System"},
            "BAT0": {"type": "Battery", "status": battery},
            "hidpp_battery_0": {"type": "Battery", "scope": "Device", "status": mouse}}


class PowerStateTest(unittest.TestCase):

    def state(self, items: dict) -> str | None:
        with tempfile.TemporaryDirectory() as d:
            write_supplies(d, items)
            return supplies.power_state(d)

    def test_the_brick_is_ac_whatever_else(self):
        for port in ("0", "1"):
            for battery in ("Charging", "Discharging", "Not charging", "Full"):
                self.assertEqual(self.state(machine(brick="1", port=port, battery=battery)),
                                 supplies.AC)

    def test_usb_c_that_charges_or_holds_the_battery_is_usbc(self):
        for battery in ("Charging", "Not charging", "Full"):
            self.assertEqual(self.state(machine(brick="0", port="1", battery=battery)),
                             supplies.USBC)

    def test_usb_c_the_battery_still_drains_with_is_battery(self):
        # Measured 2026-12-17: a dock offering 20 V at 3.75 A, the battery
        # discharging all the same.
        self.assertEqual(self.state(machine(brick="0", port="1")), supplies.BATTERY)

    def test_nothing_online_is_battery(self):
        self.assertEqual(self.state(machine(brick="0", port="0", battery="Charging")),
                         supplies.BATTERY)

    def test_a_mouse_draining_is_not_the_machine(self):
        self.assertEqual(self.state(machine(brick="0", port="1", battery="Charging")),
                         supplies.USBC)

    def test_usb_c_without_a_battery_is_usbc(self):
        self.assertEqual(self.state({PORT: {"type": "USB", "online": "1"}}), supplies.USBC)

    def test_no_supply_to_read_is_unknown(self):
        self.assertIsNone(self.state({"BAT0": {"type": "Battery", "status": "Charging"}}))
        self.assertIsNone(supplies.power_state("/nonexistent"))

    def test_external_power_is_anything_but_battery(self):
        with tempfile.TemporaryDirectory() as d:
            write_supplies(d, machine(brick="0", port="1", battery="Full"))
            self.assertIs(supplies.on_external_power(d), True)
        with tempfile.TemporaryDirectory() as d:
            write_supplies(d, machine(brick="0", port="1"))
            self.assertIs(supplies.on_external_power(d), False)
        self.assertIsNone(supplies.on_external_power("/nonexistent"))


if __name__ == "__main__":
    unittest.main()
