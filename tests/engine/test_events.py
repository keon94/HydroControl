# SPDX-License-Identifier: MIT
"""The events hub: kernel uevents read as triggers, a Watch telling its
subscribers only of a real change, bursts read once, and waking from sleep."""

import asyncio
import os
import socket
import tempfile
import threading
import unittest

from engine.battery import events as battery_events
from engine.core import events
from engine.core.models import Uevent


def kernel_msg(action, devpath, subsystem, **props):
    head = f"{action}@{devpath}".encode()
    body = [f"ACTION={action}", f"DEVPATH={devpath}", f"SUBSYSTEM={subsystem}",
            *(f"{k}={v}" for k, v in props.items())]
    return head + b"\0" + b"\0".join(x.encode() for x in body) + b"\0"


class ParseTest(unittest.TestCase):

    def test_a_kernel_message(self):
        ev = events.parse(kernel_msg(
            "change", "/devices/platform/ACPI0003:00/power_supply/AC0",
            "power_supply", POWER_SUPPLY_ONLINE="1"))
        self.assertEqual(ev.action, "change")
        self.assertEqual(ev.subsystem, "power_supply")
        self.assertEqual(ev.devpath, "/devices/platform/ACPI0003:00/power_supply/AC0")
        self.assertEqual(ev.props["POWER_SUPPLY_ONLINE"], "1")

    def test_udevs_own_messages_are_not_the_kernels(self):
        self.assertIsNone(events.parse(b"libudev\0\xfe\xed\xca\xfe" + b"\0" * 20))

    def test_junk(self):
        self.assertIsNone(events.parse(b"nothing here"))


class Counter(events.Watch):
    name = "counter"
    subsystems = ("power_supply",)

    def __init__(self, values):
        super().__init__()
        self.values = list(values)

    def read(self):
        v = self.values.pop(0)
        if isinstance(v, Exception):
            raise v
        return v


class WatchTest(unittest.TestCase):

    def test_first_read_tells_no_one(self):
        w = Counter(["ac"])
        seen = []
        w.subscribe(seen.append)
        self.assertIsNone(w.check())
        self.assertEqual(w.state, "ac")
        self.assertEqual(seen, [])

    def test_only_a_change_is_told(self):
        w = Counter(["ac", "ac", "battery", "battery"])
        seen = []
        w.subscribe(seen.append)
        for _ in range(4):
            w.check()
        self.assertEqual([(t.was, t.now) for t in seen], [("ac", "battery")])
        self.assertEqual(w.changes, 1)

    def test_a_failed_read_keeps_the_state(self):
        w = Counter(["ac", OSError("gone"), "ac"])
        seen = []
        w.subscribe(seen.append)
        w.check()
        w.check()
        self.assertEqual((w.state, w.error), ("ac", "gone"))
        w.check()
        self.assertIsNone(w.error)
        self.assertEqual(seen, [])

    def test_a_failing_subscriber_doesnt_stop_the_next(self):
        w = Counter(["ac", "battery"])
        seen = []

        def bad(_t):
            raise RuntimeError("boom")
        w.subscribe(bad)
        w.subscribe(seen.append)
        w.check()
        with self.assertLogs("openchassis.events", "ERROR"):
            w.check()
        self.assertEqual(len(seen), 1)

    def test_wants_its_subsystems_only(self):
        w = Counter([])
        self.assertTrue(w.wants(Uevent("change", "/x", "power_supply")))
        self.assertFalse(w.wants(Uevent("change", "/x", "bluetooth")))


class HubTest(unittest.TestCase):
    """The hub's loop, run here without the kernel's socket."""

    def run_hub(self, hub):
        loop = asyncio.new_event_loop()
        hub._loop = loop
        t = threading.Thread(target=loop.run_forever, daemon=True)
        t.start()

        def stop():
            loop.call_soon_threadsafe(loop.stop)
            t.join(2)
            loop.close()
        self.addCleanup(stop)
        return loop

    def test_a_burst_is_read_once(self):
        w = Counter(["ac", "battery", "battery", "battery"])
        w.settle = (0.05,)
        w.check()
        done = threading.Event()
        w.subscribe(lambda t: done.set())
        hub = events.Hub()
        hub.add(w)
        loop = self.run_hub(hub)
        ev = Uevent("change", "/x", "power_supply")
        for _ in range(3):                       # adapter, battery, USB-C port
            loop.call_soon_threadsafe(hub.dispatch, ev)
        self.assertTrue(done.wait(2))
        hub._worker.submit(lambda: None).result(2)
        self.assertEqual(w.values, ["battery", "battery"], "read once per message")
        self.assertEqual(hub.uevents, 3)

    def test_a_change_says_which_uevents_made_it_read(self):
        """The burst's uevents are the change's cause, logged with it; the
        next burst starts its own."""
        w = Counter(["ac", "battery", "ac"])
        w.settle = (0.05,)
        w.check()
        got, done = [], threading.Semaphore(0)
        w.subscribe(lambda t: (got.append(t), done.release()))
        hub = events.Hub()
        hub.add(w)
        loop = self.run_hub(hub)
        with self.assertLogs(events.log, "DEBUG") as logs:
            for dev in ("AC0", "BAT0", "AC0"):
                loop.call_soon_threadsafe(hub.dispatch, Uevent(
                    "change", f"/devices/platform/ACPI0003:00/power_supply/{dev}", "power_supply"))
            self.assertTrue(done.acquire(timeout=2))
            loop.call_soon_threadsafe(hub.dispatch, Uevent("change", "/p/BAT0", "power_supply"))
            self.assertTrue(done.acquire(timeout=2))
        self.assertEqual([(t.was, t.now, t.cause) for t in got],
                         [("ac", "battery", "kernel: change AC0, change BAT0"),
                          ("battery", "ac", "kernel: change BAT0")])
        self.assertIn("INFO:openchassis.events:counter: ac -> battery (kernel: change AC0, change BAT0)",
                      logs.output)
        self.assertIn("DEBUG:openchassis.events:uevent: change AC0 (power_supply), for counter",
                      logs.output)

    def test_a_read_that_finds_no_change_is_only_debug(self):
        w = Counter(["ac", "ac"])
        w.check()
        with self.assertLogs(events.log, "DEBUG") as logs:
            self.assertIsNone(w.check("kernel: change BAT0"))
        self.assertEqual(logs.output, ["DEBUG:openchassis.events:counter: still ac (kernel: change BAT0)"])

    def test_other_subsystems_are_ignored(self):
        w = Counter(["ac"])
        hub = events.Hub()
        hub.add(w)
        self.run_hub(hub)
        hub.dispatch(Uevent("add", "/x", "bluetooth"))
        self.assertEqual(hub._timers, {})

    def test_raw_subscribers(self):
        hub = events.Hub()
        got = []
        hub.on_uevent(("hidraw",), got.append)
        hub.dispatch(Uevent("add", "/x", "hidraw"))
        hub.dispatch(Uevent("add", "/x", "usb"))
        hub._worker.submit(lambda: None).result(2)
        self.assertEqual([e.subsystem for e in got], ["hidraw"])

    def test_waking_reads_everything_then_tells(self):
        order = []
        w = Counter(["ac", "battery"])
        w.check()
        w.subscribe(lambda t: order.append("watch"))
        hub = events.Hub()
        hub.add(w)
        hub.on_resume(lambda: order.append("resume"))
        w.subscribe(lambda t: order.append(t.cause))
        hub.resumed()
        hub._worker.submit(lambda: None).result(2)
        self.assertEqual(order, ["watch", "on waking", "resume"])
        self.assertEqual(hub.resumes, 1)

    def test_the_kernels_socket(self):
        try:
            s = events.uevent_socket()
        except OSError as e:
            self.skipTest(f"no netlink here: {e}")
        self.addCleanup(s.close)
        self.assertEqual(s.family, socket.AF_NETLINK)


class PowerSourceTest(unittest.TestCase):

    def supply(self, root, name, kind, online):
        d = os.path.join(root, name)
        os.makedirs(d)
        with open(os.path.join(d, "type"), "w") as f:
            f.write(kind + "\n")
        with open(os.path.join(d, "online"), "w") as f:
            f.write(online + "\n")

    def test_reads_the_power_supply_class(self):
        # A USB-C supply with no battery draining is USB-C (the rules:
        # tests/engine/test_supplies.py); the brick, AC.
        with tempfile.TemporaryDirectory() as root:
            self.supply(root, "ADP1", "Mains", "0")
            self.supply(root, "ucsi-source-psy-1", "USB", "1")
            self.assertEqual(battery_events.PowerSource(root).read(), "usbc")
        with tempfile.TemporaryDirectory() as root:
            self.supply(root, "ADP1", "Mains", "1")
            self.assertEqual(battery_events.PowerSource(root).read(), "ac")
        with tempfile.TemporaryDirectory() as root:
            self.supply(root, "AC0", "Mains", "0")
            self.assertEqual(battery_events.PowerSource(root).read(), "battery")
        self.assertIsNone(battery_events.PowerSource("/nonexistent").read())

    def test_listens_to_power_supply(self):
        self.assertEqual(battery_events.power_source.subsystems, ("power_supply",))


if __name__ == "__main__":
    unittest.main()
