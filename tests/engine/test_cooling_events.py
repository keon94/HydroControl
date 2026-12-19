# SPDX-License-Identifier: MIT
"""The cooling watch: the dock connected is its cooling, anything else is
air; which device is the dock is the dock adapter's say, not the engine's."""

import json
import os
import tempfile
import unittest

from vendors.models import Cooling
from vendors.protocols import DockAdapter

from engine.dock import events as dock_events
from engine.support import bluez
from engine.support.models import BtDevice
from engine.storage.jsonfile import JsonFileSection


class StubDock(DockAdapter):
    name = "Chiller"
    cooling = Cooling("water", "Water", "💧")
    tx_uuid = rx_uuid = ""
    fan_range = (0, 100)
    pump_modes = ("low",)
    default_fan, default_pump = 0, "low"

    def fan_frame(self, speed):
        return b""

    def pump_frame(self, mode):
        return b""

    def status_frame(self):
        return b""

    def init_frames(self):
        return ()


DOCK = BtDevice("AA:BB:CC:DD:EE:FF", "Chiller X200", True)
SPEAKER = BtDevice("11:22:33:44:55:66", "Speaker", True)


def watch(devices, adapter=StubDock(), address=None):
    return dock_events.CoolingWatch(adapter=lambda: adapter,
                                   connected=lambda: devices,
                                   address=lambda: address)


class CoolingWatchTest(unittest.TestCase):

    def test_the_dock_connected_is_its_cooling(self):
        self.assertEqual(watch([SPEAKER, DOCK]).read(), "water")

    def test_anything_else_is_air(self):
        self.assertEqual(watch([SPEAKER]).read(), "air")
        self.assertEqual(watch([]).read(), "air")

    def test_no_dock_in_config_is_always_air(self):
        self.assertEqual(watch([DOCK], adapter=None).read(), "air")

    def test_the_saved_address_counts_whatever_the_name(self):
        renamed = BtDevice(DOCK.address.lower(), "", True)
        self.assertEqual(watch([renamed], address=DOCK.address).read(), "water")
        self.assertEqual(watch([renamed]).read(), "air")

    def test_bluez_unreachable_is_an_error_not_air(self):
        def broken():
            raise OSError("BlueZ: not running")
        w = dock_events.CoolingWatch(adapter=StubDock, connected=broken,
                                    address=lambda: None)
        w.check()
        self.assertIsNone(w.state)
        self.assertIn("BlueZ", w.error)

    def test_kinds(self):
        self.assertEqual([c.id for c in dock_events.kinds(None)], ["air"])
        self.assertEqual([c.name for c in dock_events.kinds(StubDock())],
                         ["💨 Air", "💧 Water"])

    def test_listens_to_bluetooth(self):
        self.assertEqual(dock_events.cooling.subsystems, ("bluetooth",))
        self.assertGreater(len(dock_events.cooling.settle), 1,
                           "BlueZ lags the kernel's link: read again")

    def test_saved_address(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "lpp.json")
            self.assertIsNone(dock_events.saved_address(JsonFileSection(p)))
            with open(p, "w") as f:
                json.dump({"address": "eb:e8:ba:43:ba:17"}, f)
            self.assertEqual(dock_events.saved_address(JsonFileSection(p)), "EB:E8:BA:43:BA:17")


class BluezTest(unittest.TestCase):

    def test_parse(self):
        answer = {"type": "a{oa{sa{sv}}}", "data": [{
            "/org/bluez/hci0": {"org.bluez.Adapter1": {}},
            "/org/bluez/hci0/dev_EB": {"org.bluez.Device1": {
                "Address": {"type": "s", "data": "EB:E8:BA:43:BA:17"},
                "Name": {"type": "s", "data": "CoolingSystem LCT22002"},
                "Connected": {"type": "b", "data": True}}},
            "/org/bluez/hci0/dev_00": {"org.bluez.Device1": {
                "Address": {"type": "s", "data": "00:02:3C:7C:0C:2C"},
                "Alias": {"type": "s", "data": "Stage"},
                "Connected": {"type": "b", "data": False}}}}]}
        self.assertEqual(bluez.parse(answer), [
            BtDevice("EB:E8:BA:43:BA:17", "CoolingSystem LCT22002", True),
            BtDevice("00:02:3C:7C:0C:2C", "Stage", False)])

    def test_no_link_no_question(self):
        with tempfile.TemporaryDirectory() as d:
            os.mkdir(os.path.join(d, "hci0"))
            self.assertEqual(bluez.links(d), [])
            os.mkdir(os.path.join(d, "hci0:512"))
            self.assertEqual(bluez.links(d), ["hci0:512"])


if __name__ == "__main__":
    unittest.main()
