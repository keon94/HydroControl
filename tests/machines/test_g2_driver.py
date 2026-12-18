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
                          "charge_modes": None, "charge_limit": None,
                          "sensors": "driver"})
        self.assertIn("doesn't offer charge_limit", g.unavailable("charge_limit"))

    def test_the_charge_modes_are_withheld(self):
        # The driver offers them, but every mode charges to full (measured).
        g = self.g2(driver=True)
        self.assertTrue(g.data.driver.offers("charge_modes"))
        self.assertIn("charges to full", g.unavailable("charge_modes"))
        with self.assertRaises(Unsupported):
            g.set_charge_mode("balanced")

    def test_unbound(self):
        g = self.g2()
        self.assertTrue(g.supports("modes"))
        for cap in ("toggles", "sensors"):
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

    def test_the_two_the_driver_refuses_together(self):
        """ac_auto_boot and usb_powershare_high can't both be on: the adapter
        says so before writing, rather than leaving the driver's EINVAL."""
        self.m = FakeMachine().start()
        self.addCleanup(self.m.stop)
        self.m.bind_driver({"INOU0000:00/ac_auto_boot": "1",
                            "INOU0000:00/usb_powershare_high": "0"})
        g = loader.detect().machine
        with self.assertRaises(MachineError) as cm:
            g.set_toggle("usb_powershare_high", True)
        self.assertIn("nothing was written", str(cm.exception))
        self.assertEqual(self.read("INOU0000:00/usb_powershare_high"), "0")
        g.set_toggle("ac_auto_boot", False)
        g.set_toggle("usb_powershare_high", True)
        self.assertEqual(self.read("INOU0000:00/usb_powershare_high"), "1")

    def test_each_names_the_one_it_excludes(self):
        """The page is told which can't be on together, not left to know."""
        self.m = FakeMachine().start()
        self.addCleanup(self.m.stop)
        self.m.bind_driver({"INOU0000:00/ac_auto_boot": "0",
                            "INOU0000:00/usb_powershare_high": "0",
                            "INOU0000:00/fn_lock": "0"})
        g = loader.detect().machine
        excludes = {t.id: t.excludes for t in g.toggles()}
        self.assertEqual(excludes, {"fn_lock": (),
                                    "ac_auto_boot": ("usb_powershare_high",),
                                    "usb_powershare_high": ("ac_auto_boot",)})

    def test_known_toggles_do_not_need_the_driver(self):
        g = self.g2()
        self.assertEqual(g.toggles() if g.supports("toggles") else [], [])
        self.assertIn("usb_powershare_high",
                      [t.id for t in g.data.driver.known_toggles()])

    def test_without_root(self):
        g = self.g2(driver=True)
        os.chmod(self.m.sys_path("INOU0000:00/fn_lock"), 0o444)
        if os.access(self.m.sys_path("INOU0000:00/fn_lock"), os.W_OK):
            self.skipTest("running as real root")
        with self.assertRaises(MachineError) as cm:
            g.set_toggle("fn_lock", True)
        self.assertIn("needs root; nothing was written", str(cm.exception))


class ChargeModes(G2DriverTest):
    """The driver's charge modes, asked directly: the G2 withholds them."""

    def test_control_center_names(self):
        d = self.g2(driver=True).data.driver
        self.assertEqual([m.id for m in d.charge_modes()],
                         ["stationary", "long_haul", "balanced"])
        self.assertEqual(d.current_charge_mode(), "long_haul")

    def test_unbound_charge_modes_are_still_unsupported(self):
        with self.assertRaises(Unsupported):
            self.g2().charge_modes()

    def test_set(self):
        d = self.g2(driver=True).data.driver
        d.set_charge_mode("balanced")
        self.assertEqual(self.read("BAT0/charge_types"), "Trickle Standard [Long_Life]")
        self.assertEqual(d.current_charge_mode(), "balanced")

    def test_an_unknown_mode_writes_nothing(self):
        d = self.g2(driver=True).data.driver
        with self.assertRaises(MachineError):
            d.set_charge_mode("turbo")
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


class Duty(G2DriverTest):

    def test_pwm_is_reported_raw(self):
        self.m = FakeMachine().start()
        self.addCleanup(self.m.stop)
        files = {"hwmon/hwmon7/name": "uniwill", "hwmon/hwmon7/pwm1": "87",
                 "hwmon/hwmon7/pwm2": "90"}
        self.m.bind_driver(files)
        g = loader.detect().machine
        self.assertEqual([(r.id, r.unit, r.value) for r in g.sensors()],
                         [("pwm1", "PWM", 87), ("pwm2", "PWM", 90)])


class Engine(G2DriverTest):
    """What the engine asks the driver for, beyond capabilities."""

    def test_the_profile_button(self):
        g = self.g2(driver=True)
        key = g.data.driver.profile_button()
        self.assertEqual((key.device, key.code), ("Uniwill WMI hotkeys", 184))

    def test_health_reads_the_host_control_bit(self):
        g = self.g2(driver=True)
        [c] = g.data.driver.health()
        self.assertTrue(c.ok)
        self.assertFalse(c.reload_fixes)
        self.assertEqual(self.m.ec_writes, [])

    def test_health_says_when_the_ec_stopped_listening(self):
        g = self.g2(driver=True, regs={0x0741: 0x00})
        [c] = g.data.driver.health()
        self.assertFalse(c.ok)
        self.assertTrue(c.reload_fixes and c.needs_root)
        self.assertIn("reload", c.remedy)

    def test_no_health_without_the_driver(self):
        self.assertEqual(self.g2().data.driver.health(), [])


if __name__ == "__main__":
    unittest.main()
