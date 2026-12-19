# SPDX-License-Identifier: MIT
"""What the engine reads about a machine's devices besides its EC.

machine.peripherals() hands out config/'s keyboard, light bar, panel profile
and dock; hardware.power_supply() finds the battery and the charger by what
they are rather than by name; and the driver adapter says which kernel
modules the doctor must look for.
"""

import os
import shutil
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

from engine.core import hardware, machine
from tests.machines import peripherals as config_peripherals
from tests.machines.fake_machine import G1_KEY, G2_DMI
from vendors import loader
from vendors.models import Detected, Peripherals, Silicon, Variant


class MachinePeripherals(unittest.TestCase):

    def setUp(self):
        self.addCleanup(machine.pin, machine.UNIDENTIFIED)

    def test_the_identified_machines(self):
        p = config_peripherals.of()
        m = SimpleNamespace(data=SimpleNamespace(peripherals=p))
        machine.pin(Detected(m, None, "test"))
        self.assertIs(machine.peripherals(), p)

    def test_pinned_unidentified_has_none(self):
        machine.pin(machine.UNIDENTIFIED)
        self.assertEqual(machine.peripherals(), Peripherals())

    def by_dmi(self, dmi):
        machine.pin(None)
        with mock.patch.object(machine, "get", return_value=None), \
             mock.patch.object(loader, "read_dmi", return_value=dmi), \
             mock.patch.object(loader, "read_hardware", return_value=Silicon()):
            return machine.peripherals()

    def test_before_the_chassis_can_be_read_dmi_names_the_variant(self):
        """The chin bar is restored at boot, maybe before acpi_call loads."""
        p = self.by_dmi(G2_DMI)
        self.assertIsNotNone(p.keyboard)
        self.assertIsNotNone(p.lightbar)

    def _g1_dmi(self):
        g1 = loader.load().variants[G1_KEY]
        return {k: vals[0] for k, vals in g1.data["match"]["dmi"].items()}

    def test_an_untested_variant_gets_its_own_by_dmi(self):
        p = self.by_dmi(self._g1_dmi())
        self.assertIsNotNone(p.keyboard)
        self.assertIsNotNone(p.lightbar)

    def test_a_refused_variant_gets_nothing_by_dmi(self):
        with mock.patch.object(Variant, "refused", new_callable=mock.PropertyMock,
                               return_value="kept as a record"):
            self.assertEqual(self.by_dmi(self._g1_dmi()), Peripherals())

    def test_an_unknown_machine_gets_nothing(self):
        self.assertEqual(self.by_dmi({"sys_vendor": "Nobody"}), Peripherals())


class PowerSupply(unittest.TestCase):

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)

    def supply(self, name, kind, scope=None):
        d = os.path.join(self.root, name)
        os.makedirs(d)
        with open(os.path.join(d, "type"), "w") as fh:
            fh.write(kind + "\n")
        if scope:
            with open(os.path.join(d, "scope"), "w") as fh:
                fh.write(scope + "\n")
        return d

    def test_found_by_type_whatever_the_name(self):
        bat = self.supply("BAT1", "Battery")
        ac = self.supply("ADP1", "Mains")
        self.assertEqual(hardware.power_supply("Battery", self.root), bat)
        self.assertEqual(hardware.power_supply("Mains", self.root), ac)

    def test_a_mouse_battery_is_not_the_laptops(self):
        self.supply("hidpp_battery_0", "Battery", scope="Device")
        bat = self.supply("BAT0", "Battery")
        self.assertEqual(hardware.power_supply("Battery", self.root), bat)

    def test_none_reads_as_absent(self):
        self.supply("ucsi-source-psy-USBC000:001", "USB")
        path = hardware.power_supply("Battery", self.root)
        self.assertFalse(os.path.exists(path))
        self.assertIsNone(hardware.battery_text("capacity", path))


class DriverRequires(unittest.TestCase):

    def test_the_chassis_names_its_modules(self):
        config = loader.load()
        drv = loader.driver_adapter("uniwill", config.chassis["uniwill"])
        self.assertEqual(drv.requires(), ["acpi_call"])
