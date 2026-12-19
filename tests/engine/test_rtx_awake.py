# SPDX-License-Identifier: MIT
"""Why the RTX is awake: a driver with runtime D3 off, a display lit on it,
or what holds it open; and how long, since boot when it never slept."""

import os
import shutil
import tempfile
import unittest
from unittest import mock

from engine.gpu import device


def put(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(text)


class Readings(unittest.TestCase):

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        self.gpu = os.path.join(self.d, "0000:01:00.0")
        self.nvidia = os.path.join(self.d, "nvidia")

    def d3(self, line: str) -> bool | None:
        put(os.path.join(self.nvidia, "0000:01:00.0", "power"),
            f"{line}\nVideo Memory:               Active\n")
        return device.runtime_d3(self.gpu, nvidia=self.nvidia)

    def test_the_drivers_runtime_d3_status(self):
        self.assertIs(self.d3("Runtime D3 status:          Disabled by default"), False)
        self.assertIs(self.d3("Runtime D3 status:          Enabled (fine-grained)"), True)

    def test_a_driver_that_doesnt_say(self):
        self.assertIsNone(device.runtime_d3(self.gpu, nvidia=self.nvidia))
        self.assertIsNone(self.d3("Tegra iGPU Rail-Gating:     Disabled"))
        self.assertIsNone(device.runtime_d3(None))

    def test_only_connected_outputs_count_as_displays(self):
        card = os.path.join(self.gpu, "drm", "card0")
        put(os.path.join(card, "card0-HDMI-A-1", "status"), "connected")
        put(os.path.join(card, "card0-eDP-2", "status"), "disconnected")
        put(os.path.join(card, "card0-DP-6", "status"), "disconnected")
        self.assertEqual(device.dgpu_displays(self.gpu), ["HDMI-A-1"])
        self.assertEqual(device.dgpu_displays(None), [])


class Watch(unittest.TestCase):

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        holders = mock.patch.object(device, "dgpu_holders", return_value=["llama-server (1)"])
        holders.start()
        self.addCleanup(holders.stop)

    def power(self, status: str, suspended_ms: str) -> None:
        put(os.path.join(self.d, "power", "runtime_status"), status)
        put(os.path.join(self.d, "power", "runtime_suspended_time"), suspended_ms)

    def test_awake_since_boot_when_it_never_slept(self):
        self.power("active", "0")
        with mock.patch.object(device, "_uptime", return_value=7200.0):
            s = device.RtxWatch(self.d).status()
        self.assertAlmostEqual(s["awake_s"], 7200, delta=2)
        self.assertEqual(s["holders"], ["llama-server (1)"])
        self.assertIn("runtime_d3", s)
        self.assertEqual(s["displays"], [])

    def test_counted_from_the_first_look_when_it_slept_before(self):
        self.power("active", "5000")
        with mock.patch.object(device, "_uptime", side_effect=AssertionError("asked")):
            self.assertLessEqual(device.RtxWatch(self.d).status()["awake_s"], 1)

    def test_asleep_it_says_no_more(self):
        self.power("suspended", "5000")
        with mock.patch.object(device, "dgpu_holders", side_effect=AssertionError("walked /proc")):
            self.assertEqual(device.RtxWatch(self.d).status(),
                             {"present": True, "state": "suspended"})


if __name__ == "__main__":
    unittest.main()
