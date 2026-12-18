# SPDX-License-Identifier: MIT
"""The power watcher: told of a change, it acts once; it re-asserts only
while engaged; and battery lighting sees Power Saver's effect."""

import unittest
from unittest import mock

from hydroc.battery import supplies
from hydroc.battery import events as battery_events
from hydroc.battery.watcher import PowerWatcher
from hydroc.core import events


class FakeSaver:
    def __init__(self, active=False):
        self.active = active
        self.calls = 0

    def reconcile(self, profile, on_battery):
        self.calls += 1
        return {"changed": self.calls == 1, "active": self.active, "actions": []}


class FakeLight:
    def __init__(self):
        self.calls = 0

    def reconcile(self, profile, on_battery):
        self.calls += 1
        return {"changed": False, "actions": []}


class SaverTimingTest(unittest.TestCase):

    def watcher(self, saver, profile=None, ext=False):
        self.profile = profile if profile is not None else {"power_saver": "auto"}
        self.ext = ext
        self.load = lambda: (self.profile, "/x")
        p = mock.patch.object(supplies, "on_external_power", lambda: self.ext)
        p.start()
        self.addCleanup(p.stop)
        w = PowerWatcher(light=FakeLight(), saver=saver, load=lambda: self.load(),
                         update=lambda change: "/x", hub=events.Hub())
        self.addCleanup(lambda: w._timer and w._timer.cancel())
        return w

    def test_acts_once_per_change(self):
        s = FakeSaver()
        w = self.watcher(s)
        w.reconcile()
        w.reconcile()
        self.assertEqual(s.calls, 1, "re-ran with nothing changed and nothing engaged")
        self.ext = True                                      # plugged in
        w.reconcile()
        self.assertEqual(s.calls, 2)

    def test_no_timer_unless_engaged(self):
        w = self.watcher(FakeSaver(active=False))
        w.reconcile()
        self.assertIsNone(w._timer, "a timer runs with nothing to re-assert")

    def test_reasserts_while_engaged(self):
        s = FakeSaver(active=True)
        w = self.watcher(s)
        w.reconcile()
        self.assertIsNotNone(w._timer, "engaged, and nothing will re-assert it")
        self.assertEqual(w._timer.interval, w.REASSERT_S)
        w._reassert()                                        # the timer firing
        self.assertEqual(s.calls, 2)

    def test_mode_change_acts_immediately(self):
        s = FakeSaver()
        w = self.watcher(s)
        w.reconcile()
        self.profile = {"power_saver": "on"}
        w.reconcile()
        self.assertEqual(s.calls, 2)

    def test_forced_acts_with_nothing_changed(self):
        s = FakeSaver()
        w = self.watcher(s)
        w.reconcile()
        w.reconcile(force=True)
        self.assertEqual(s.calls, 2)

    def test_a_failure_is_kept_and_retried(self):
        w = self.watcher(FakeSaver())

        def broken():
            raise SystemExit("profile unreadable")
        self.load = broken
        w.reconcile()
        self.load = lambda: (self.profile, "/x")
        self.assertEqual(w.error, "profile unreadable")
        self.assertIsNotNone(w._timer, "a failure with nothing to retry it")
        w._reassert()
        self.assertIsNone(w.error)


class SubscribesTest(unittest.TestCase):
    """It is told; it doesn't ask."""

    def test_power_source_and_resume_and_devices(self):
        hub = events.Hub()
        w = PowerWatcher(light=FakeLight(), saver=FakeSaver(), load=lambda: ({}, None),
                         update=lambda change: None, hub=hub)
        with mock.patch.object(battery_events, "power_source",
                               battery_events.PowerSource("/nonexistent")) as src:
            w.start()
            self.assertEqual(len(src._subs), 1)
        self.assertEqual(hub._started, [w.reconcile], "no reconcile for the state at start")
        self.assertEqual(hub._woke, [w.on_resume])
        self.assertEqual([s for s, _ in hub._raw], [("usb", "hidraw")])


class LightKeyTest(unittest.TestCase):

    def test_lighting_is_off_while_power_saver_engaged(self):
        prof = {"power_saver": "auto", "battery_lighting": "keep"}
        self.assertEqual(PowerWatcher.light_key(prof, False), (False, "off"))

    def test_lighting_follows_its_own_setting_on_ac(self):
        prof = {"power_saver": "auto", "battery_lighting": "dim"}
        self.assertEqual(PowerWatcher.light_key(prof, True), (True, "dim"))

    def test_power_saver_off_leaves_lighting_alone(self):
        prof = {"power_saver": "off", "battery_lighting": "dim"}
        self.assertEqual(PowerWatcher.light_key(prof, False), (False, "dim"))


if __name__ == "__main__":
    unittest.main()
