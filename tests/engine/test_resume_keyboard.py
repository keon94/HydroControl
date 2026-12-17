# SPDX-License-Identifier: MIT
"""The keyboard is relit after a system sleep, at the level it should have.

It comes back from sleep dark and nothing in the host resent its lighting:
kbctrl's daemon used to, from a sleep hook, and HydroControl's resume unit
cannot -- hydroc-server owns the keyboard.
"""

import os
import tempfile
import unittest
from unittest import mock

from hydroc.battery import dimming as batterylight
from hydroc import server
from hydroc.core.models import Uevent


class Kbd:
    def __init__(self, reads=0, connected=True):
        self.reads = reads
        self.connected = connected
        self.sent = []

    def get(self):
        return self.reads if self.connected else None

    def set(self, n):
        self.sent.append(n)


class ResumeLevelTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.kbd = Kbd()
        self.bl = batterylight.BatteryLighting(
            self.kbd.get, self.kbd.set, lambda p: None,
            state_path=os.path.join(self.tmp.name, "bl.json"))

    def test_on_ac_resends_the_saved_level(self):
        r = self.bl.resume({"kb_brightness": 34})
        self.assertEqual(self.kbd.sent, [34])
        self.assertTrue(r["changed"])

    def test_without_a_saved_level_uses_the_fallback(self):
        self.bl.resume({})
        self.assertEqual(self.kbd.sent, [batterylight.FALLBACK_KEYBOARD])

    def test_battery_off_stays_off(self):
        self.kbd.reads = 34
        self.bl.reconcile({"battery_lighting": "off", "kb_brightness": 34}, True)
        self.kbd.sent.clear()
        self.bl.resume({"battery_lighting": "off", "kb_brightness": 34})
        self.assertEqual(self.kbd.sent, [0], "relit a keyboard battery lighting had off")

    def test_battery_dim_stays_dim(self):
        self.kbd.reads = 34
        self.bl.reconcile({"battery_lighting": "dim", "kb_brightness": 34}, True)
        self.kbd.sent.clear()
        self.bl.resume({"battery_lighting": "dim", "kb_brightness": 34})
        self.assertEqual(self.kbd.sent, [batterylight.DIM_KEYBOARD])

    def test_not_connected_raises_so_the_caller_retries(self):
        self.kbd.connected = False
        with self.assertRaises(OSError):
            self.bl.resume({"kb_brightness": 34})
        self.assertEqual(self.kbd.sent, [])


class FakeLight:
    def __init__(self, fail=0):
        self.fail = fail
        self.calls = 0

    def resume(self, profile):
        self.calls += 1
        if self.calls <= self.fail:
            raise OSError("not yet")
        return {"changed": True, "actions": ["re-sent"]}


class ResumeTest(unittest.TestCase):
    """Told of a wake, the keyboard is relit; while USB settles, each device
    that appears is a cue to try again, until the window closes."""

    def watcher(self, light):
        for target, attr, new in (
                (server, "_battery_light", light),
                (server, "load_profile", lambda: ({}, "/x")),
                (server.batterylight, "on_external_power", lambda: True)):
            p = mock.patch.object(target, attr, new)
            p.start()
            self.addCleanup(p.stop)
        w = server.PowerWatcher()
        w.reconcile = lambda force=False: None
        w._after = mock.Mock()
        return w

    def test_resume_relights_and_reasserts(self):
        light = FakeLight()
        w = self.watcher(light)
        w._seen_saver = ("x",)
        w.on_resume()
        self.assertEqual(light.calls, 1)
        self.assertIsNone(w._seen_saver, "Power Saver not re-asserted on resume")
        self.assertIsNone(w._kbd_resume_until)

    def test_keyboard_retried_as_devices_appear(self):
        light = FakeLight(fail=2)
        w = self.watcher(light)
        w.on_resume()
        self.assertIsNotNone(w._kbd_resume_until)
        add = Uevent("add", "/devices/x", "hidraw")
        w._on_device(Uevent("remove", "/devices/x", "hidraw"))
        self.assertEqual(light.calls, 1, "retried on a device leaving")
        w._on_device(add)
        w._on_device(add)
        self.assertEqual(light.calls, 3)
        self.assertIsNone(w._kbd_resume_until)
        w._on_device(add)
        self.assertEqual(light.calls, 3, "kept going after success")

    def test_keyboard_gives_up_after_the_window(self):
        light = FakeLight(fail=999)
        w = self.watcher(light)
        w.on_resume()
        w._after.assert_called_once_with(w.RESUME_RETRY_S, w._keyboard_after_resume)
        w._kbd_resume_until = 0.0                            # the window closed
        w._keyboard_after_resume()
        self.assertIsNone(w._kbd_resume_until)

    def test_nothing_without_a_resume(self):
        light = FakeLight()
        w = self.watcher(light)
        w._on_device(Uevent("add", "/devices/x", "usb"))
        w._keyboard_after_resume()
        self.assertEqual(light.calls, 0)


if __name__ == "__main__":
    unittest.main()
