# SPDX-License-Identifier: MIT
"""What the G2 gets from uniwill-laptop: the capabilities its class leaves
out, through vendors/chassis/uniwill/driver.py, built by detect() from the
real config/ and the driver's sysfs faked as the G2 showed it."""

import os
import unittest

from tests.machines.fake_machine import FakeMachine
from vendors import loader
from vendors.protocols import MachineError, Unsupported


class G2DriverTest(unittest.TestCase):

    def g2(self, **kw):
        self.m = FakeMachine(**kw).start()
        self.addCleanup(self.m.stop)
        d = loader.detect()
        self.assertIsNotNone(d.machine, d.why + (d.error or ""))
        return d.machine

    def read(self, rel):
        with open(self.m.sys_path(rel)) as fh:
            return fh.read().strip()


class Provenance(G2DriverTest):

    def test_bound(self):
        g = self.g2(driver=True)
        self.assertEqual({c: g.source(c) for c in
                          ("modes", "gpu_mode", "toggles", "charge_modes",
                           "charge_limit", "sensors")},
                         {"modes": "config", "gpu_mode": "config", "toggles": "driver",
                          "charge_modes": "driver", "charge_limit": None,
                          "sensors": "driver"})
        self.assertIn("doesn't offer charge_limit", g.unavailable("charge_limit"))

    def test_unbound(self):
        g = self.g2()
        self.assertTrue(g.supports("modes"))
        for cap in ("toggles", "charge_modes", "sensors"):
            self.assertIsNone(g.source(cap))
            self.assertIn("uniwill-laptop driver, which isn't bound", g.unavailable(cap))
        with self.assertRaises(Unsupported):
            g.sensors()

    def test_binding_later_is_seen(self):
        g = self.g2()
        self.assertFalse(g.supports("toggles"))
        self.m.bind_driver()
        self.assertTrue(g.supports("toggles"))


class Toggles(G2DriverTest):

    def test_only_what_the_driver_exposes(self):
        g = self.g2(driver=True)
        self.assertEqual([t.id for t in g.toggles()],
                         ["fn_lock", "super_key_enable", "ac_auto_boot"])
        self.assertEqual((g.toggle("fn_lock"), g.toggle("super_key_enable")), (False, True))

    def test_set_through_sysfs_never_the_ec(self):
        g = self.g2(driver=True)
        g.set_toggle("fn_lock", True)
        self.assertEqual(self.read("INOU0000:00/fn_lock"), "1")
        self.assertEqual(self.m.ec_writes, [])
        self.assertEqual(self.m.uefi_writes, [])

    def test_one_the_machine_lacks(self):
        g = self.g2(driver=True)
        with self.assertRaises(Unsupported):
            g.set_toggle("usb_powershare_high", True)

    def test_without_root(self):
        g = self.g2(driver=True)
        os.chmod(self.m.sys_path("INOU0000:00/fn_lock"), 0o444)
        if os.access(self.m.sys_path("INOU0000:00/fn_lock"), os.W_OK):
            self.skipTest("running as real root")
        with self.assertRaises(MachineError) as cm:
            g.set_toggle("fn_lock", True)
        self.assertIn("needs root; nothing was written", str(cm.exception))


class ChargeModes(G2DriverTest):

    def test_control_center_names(self):
        g = self.g2(driver=True)
        self.assertEqual([m.id for m in g.charge_modes()],
                         ["stationary", "long_haul", "balanced"])
        self.assertEqual(g.current_charge_mode(), "long_haul")

    def test_set(self):
        g = self.g2(driver=True)
        g.set_charge_mode("balanced")
        self.assertEqual(self.read("BAT0/charge_types"), "Trickle Standard [Long_Life]")
        self.assertEqual(g.current_charge_mode(), "balanced")

    def test_an_unknown_mode_writes_nothing(self):
        g = self.g2(driver=True)
        with self.assertRaises(MachineError):
            g.set_charge_mode("turbo")
        self.assertEqual(self.read("BAT0/charge_types"), "Trickle [Standard] Long_Life")


class ChargeLimit(G2DriverTest):

    def test_when_the_driver_claims_it(self):
        self.m = FakeMachine().start()
        self.addCleanup(self.m.stop)
        self.m.bind_driver({"BAT0/charge_control_end_threshold": "80"})
        g = loader.detect().machine
        self.assertEqual(g.charge_limit(), 80)
        g.set_charge_limit(70)
        self.assertEqual(self.read("BAT0/charge_control_end_threshold"), "70")
        with self.assertRaises(MachineError):
            g.set_charge_limit(0)


class Sensors(G2DriverTest):

    def test_the_driver_labels_and_units(self):
        g = self.g2(driver=True)
        self.assertEqual([(r.id, r.label, r.unit, r.value) for r in g.sensors()],
                         [("cpu_temp", "CPU", "°C", 56.0), ("gpu_temp", "GPU", "°C", 44.0),
                          ("fan1", "Main", "RPM", 1974), ("fan2", "Secondary", "RPM", 2013)])

    def test_an_unreadable_sensor_is_none_not_zero(self):
        g = self.g2(driver=True)
        with open(self.m.sys_path("hwmon/hwmon7/fan2_input"), "w") as fh:
            fh.write("garbage\n")
        self.assertIsNone(g.sensors()[-1].value)


if __name__ == "__main__":
    unittest.main()
