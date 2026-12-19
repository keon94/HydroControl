# SPDX-License-Identifier: MIT
"""
engine.dock.service — the Bluetooth LE link to the cooling dock, as one of the
server's services.

It runs on a thread of its own, with its own asyncio loop, because bleak
needs one and because the link's waits (a scan, a reconnect backoff, a
bluetoothctl call of up to 30 s) must hold up nothing else: not the HTTP
requests, not the EC. The server reaches it with DockService.call, which
runs one request on that loop and waits for the answer.

The dock is optional hardware. On a machine with none in config/, without
bleak importable by root, or with OPENCHASSIS_DOCK=off in the server's
environment, the service doesn't start a link, says why, and the UI hides
the dock's section -- that is the whole failure mode, and nothing else
degrades. bleak is imported only here, and only when there is a dock to
look for.

One owner per device: only this process holds the link (DESIGN.md §6).
Another program holding it (LibreLPP's daemon) has to be stopped.

What the dock advertises as and the frames it takes come from config/ and
vendors/, as this machine's DockAdapter (machine.peripherals().dock).

The fan and the pump are each the system's or a curve (engine.dock.curves).
The system's: nothing is sent after the connect sequence, so the dock runs
at what that sets, or at what other software tells it. A curve: every
FOLLOW_SECONDS the hotter of the CPU and GPU is read, and the fan or pump
is sent what its curve says, when that changes.

The fill routine (DockAdapter.prime_steps), when the dock has one, runs coolant
through the loop to push air out of it. It runs as a task beside the others,
and while it does the curves send nothing: when it ends, however it ends, the
dock leaves fill mode, goes back to what the connect sequence sets, and the
curves take over again. The dock's flow meter (DockAdapter.flow_of) is read
from what it sends, and every change goes to the journal.

Protocol credit: LibreLPP (https://github.com/Sebastian-Alexis/LibreLPP, MIT,
Copyright (c) 2024 sra). See vendors/brands/eluktronics/lpp.py.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import dataclasses
import logging
import os
import subprocess
import threading
import time

from vendors.models import DockLight, DockStep
from vendors.protocols import DockAdapter

from engine.core import machine
from engine.core.hardware import reader
from engine.core.services import Service
from engine.dock import curves, light
from engine.dock.address import AddressError, parse as parse_address
from engine.dock.models import DockCurves
from engine.dock.state import open_state
from engine.storage.base import Section

SCAN_TIMEOUT = 8.0
KEEPALIVE_SECONDS = 30.0
FOLLOW_SECONDS = 2.0                         # how often a curve reads the temperature
RECONNECT_BACKOFF = (2, 5, 10, 20, 30, 60)   # seconds, then repeats the last


_log = logging.getLogger("openchassis.dock")
OFF_VALUES = ("off", "0", "no", "false")      # OPENCHASSIS_DOCK: the link not started


def log(msg: str) -> None:
    _log.info("%s", msg)


class DockLink:
    """The BLE link and the intent we want the dock to be in.

    The dock forgets its settings when it loses power, exactly like the EC
    forgets its power limits -- so the state kept here is *intent*, and it is
    re-sent on every successful connect. That is the same split the rest of
    the project draws between a saved profile and live hardware.
    """

    def __init__(self, proto: DockAdapter, *, kept: Section | None = None) -> None:
        self.proto = proto
        self._kept = kept or open_state()
        self.client = None
        self.connected = False
        self.address: str | None = None
        self.pinned: str | None = None           # the owner's address: tried first, scanned for alone
        self.unit = ""                           # what it advertises as in full, once seen
        # What the dock was last sent, the connect sequence's included.
        self.fan: int = proto.default_fan
        self.pump: str = proto.default_pump
        self.curves = DockCurves()               # both the system's
        self.light: DockLight | None = None      # the system's
        self.follower = curves.Follower()
        self.temp_c: float | None = None         # the hotter of CPU and GPU, last read
        self.temp_error: str | None = None
        self.last_error: str | None = None
        self.last_notification: str | None = None
        self.notifications: list[dict] = []      # ring buffer, newest last
        self.connected_since: float | None = None
        self.flow: bool | None = None            # the dock's flow meter, last report
        self.flow_since: float | None = None
        self.priming: dict | None = None         # the fill routine, while it runs
        # Let go at the user's word: no reconnecting until they connect it.
        self.held = False
        self._release: asyncio.Event | None = None
        self._prime_task: asyncio.Task | None = None
        # Each connect subscribes a new client, and bleak keeps calling the
        # old one's handler too: reports from an older connection are dropped.
        self._link_gen = 0
        # One sequence of sends at a time: the connect sequence, a follow,
        # a curve handed back. Made on first use, on the link's own loop.
        self._send_lock: asyncio.Lock | None = None
        self._load_state()

    # -- intent ------------------------------------------------------------

    def _load_state(self) -> None:
        try:
            saved = self._kept.read()
        except OSError as e:
            log(f"{self._kept.where}: {e}; left to the system")
            return
        addr = saved.get("address")
        if isinstance(addr, str) and addr:
            self.address = addr
        try:
            self.pinned = parse_address(saved.get("pinned"))
        except (AddressError, AttributeError):
            log(f"{self._kept.where}: pinned address {saved.get('pinned')!r} isn't one; not pinned")
        self.held = saved.get("held") is True
        if isinstance(saved.get("unit"), str):
            self.unit = saved["unit"]
        self.curves, problems = curves.from_state(
            saved, self.proto.fan_range, self.proto.pump_modes, self.proto.pump_off)
        self.light, light_problems = light.from_state(saved, self.proto.light_effects_of(self.unit))
        for p in problems + light_problems:
            log(f"{self._kept.where}: {p}; left to the system")

    def _save_state(self) -> None:
        try:
            self._kept.write({
                "address": self.address, "pinned": self.pinned, "unit": self.unit, "held": self.held,
                **curves.to_state(self.curves), "light": light.as_dict(self.light)})
        except OSError as e:
            log(f"could not save state: {e}")

    # -- transport ---------------------------------------------------------

    def _on_disconnect(self, _client) -> None:
        log("disconnected")
        self._lost()

    def _lost(self) -> None:
        self.connected = False
        self.connected_since = None
        self.flow = self.flow_since = None

    def _sending(self) -> asyncio.Lock:
        if self._send_lock is None:
            self._send_lock = asyncio.Lock()
        return self._send_lock

    def _on_notify(self, _sender, data: bytearray) -> None:
        """Capture what the dock says, so the channel can be decoded later.

        Nothing is known about this payload -- LibreLPP logs these and never
        parses them. But the Windows app has `strPumpStatus` and `LCPUMP_DUTY`,
        so the dock evidently *does* report state, and this is where it would
        arrive. Keep a short history with timestamps so frames can be
        correlated against commands we sent, which is a far cheaper route to
        the format than disassembling a .NET Native binary.
        """
        frame = bytes(data)
        self.last_notification = frame.hex(" ")
        self.notifications.append({"t": round(time.time(), 3),
                                   "hex": frame.hex(" "), "len": len(frame)})
        del self.notifications[:-40]          # keep the last 40
        flow = self.proto.flow_of(frame)
        if flow is None:
            log(f"dock says: {self._readable(frame)}")
        elif flow != self.flow:
            self.flow, self.flow_since = flow, time.time()
            if self.priming is None:          # the fill routine stops it on purpose
                log("flow: coolant flowing" if flow else
                    f"flow: the dock reports NO coolant flow ({frame.hex(' ')}), "
                    f"pump {self.pump}")

    @staticmethod
    def _readable(frame: bytes) -> str:
        """Its ASCII lines (the firmware version) as text, the rest as hex."""
        try:
            text = frame.decode("ascii").strip("\x00\r\n ")
        except UnicodeDecodeError:
            return frame.hex(" ")
        return repr(text) if text and text.isprintable() else frame.hex(" ")

    async def send(self, frame: bytes) -> bool:
        """Write one frame. False if the link is down.

        The NUS TX characteristic is write-without-response, so a True here
        means "handed to the adapter", NOT "the dock acted on it". There is no
        acknowledgement to check, and status() says so rather than implying a
        readback this transport cannot provide.
        """
        if not self.connected or self.client is None:
            return False
        try:
            await self.client.write_gatt_char(self.proto.tx_uuid, frame, response=False)
            return True
        except Exception as e:
            self.last_error = str(e)
            self.connected = False
            return False

    @staticmethod
    def _dbus_path(address: str) -> str | None:
        """BlueZ's D-Bus object path for a known address, if it exists.

        `/org/bluez/hci0/dev_AA_BB_CC_DD_EE_FF`. Confirmed against the live
        object tree rather than assumed, because a path we invent is exactly
        the kind of plausible-but-unchecked value this project keeps getting
        burned by.
        """
        node = "dev_" + address.upper().replace(":", "_")
        try:
            r = subprocess.run(["busctl", "--system", "tree", "org.bluez"],
                               capture_output=True, text=True, timeout=15)
        except Exception:
            return None
        for line in r.stdout.splitlines():
            # tree output is drawn with box characters; take the path itself
            m = line.strip().split("/org/bluez/")
            if len(m) < 2:
                continue
            path = "/org/bluez/" + m[1].strip()
            if path.endswith(node):
                return path
        return None

    async def _attach_by_path(self, address: str, path: str) -> bool:
        """Connect using BlueZ's existing device object, skipping discovery.

        bleak's BlueZ backend only scans when it does not already know the
        D-Bus path:

            if self._device_path is None:
                device = await BleakScanner.find_device_by_address(...)

        Handing it a BLEDevice whose details carry the path takes that branch
        out of play. That matters because this dock stops advertising once it
        has been connected and dropped, so discovery can never find it again
        even though BlueZ still holds a complete device object, GATT services
        and all.
        """
        from bleak import BleakClient
        from bleak.backends.device import BLEDevice
        try:
            dev = BLEDevice(address, self.proto.name,
                            {"path": path, "props": {}})
            self.client = BleakClient(dev,
                                      disconnected_callback=self._on_disconnect)
            await self.client.connect()
            return True
        except Exception as e:
            self.last_error = f"attach via {path} failed: {e}"
            self.client = None
            return False

    @staticmethod
    def _bluez_connect(address: str) -> bool:
        """Ask BlueZ to open a directed connection to a known address.

        bleak's connect() needs the device present in BlueZ's discovered-object
        tree, so it fails with "Device ... was not found" for a dock that is
        cached but not advertising. This dock stops advertising once it has
        been connected and then disconnected -- which made every server
        restart look like it needed a power cycle. `bluetoothctl connect` does
        a directed connection from the cache and succeeds where a scan cannot,
        and once BlueZ holds the link bleak can attach to it normally.
        """
        try:
            r = subprocess.run(["bluetoothctl", "connect", address],
                               capture_output=True, text=True, timeout=30)
            return "successful" in (r.stdout + r.stderr).lower()
        except Exception:
            return False

    @staticmethod
    def _unit_name(address: str) -> str:
        """What the device at `address` advertises as, as BlueZ holds it; ""
        if it can't say. Units of one dock differ in what they run."""
        try:
            r = subprocess.run(["bluetoothctl", "info", address],
                               capture_output=True, text=True, timeout=10)
        except Exception:
            return ""
        for line in r.stdout.splitlines():
            key, _, value = line.strip().partition(": ")
            if key == "Name":
                return value.strip()
        return ""

    async def _attach(self, address: str) -> bool:
        """Open the link to one address. Sets last_error on failure."""
        from bleak import BleakClient
        try:
            self.client = BleakClient(address,
                                      disconnected_callback=self._on_disconnect)
            await self.client.connect()
            return True
        except Exception as e:
            self.last_error = (f"connect to {address} failed: {e}. If LibreLPP is "
                               "installed, stop it: systemctl --user stop lpp-daemon")
            self.client = None
            return False

    def _known_addresses(self) -> list[str]:
        """Addresses BlueZ already knows about, newest listing first.

        Covers the case this service cannot otherwise reach: a dock that is
        already connected (so it does not advertise and a scan cannot see it)
        and whose address we have not saved yet. bluetoothctl is not elegant,
        but it needs no extra dependency and it is what BlueZ will answer with.
        """
        out: list[str] = []
        for args in (["devices", "Connected"], ["devices", "Paired"], ["devices"]):
            try:
                r = subprocess.run(["bluetoothctl", *args], capture_output=True,
                                   text=True, timeout=10)
            except Exception:
                continue
            for line in r.stdout.splitlines():
                parts = line.split(maxsplit=2)
                if len(parts) >= 3 and parts[0] == "Device" \
                        and self.proto.is_dock(parts[2]):
                    if parts[1] not in out:
                        out.append(parts[1])
        return out

    async def connect(self) -> bool:
        from bleak import BleakScanner

        want_mac = (self.pinned or "").lower()

        # Try a known address FIRST, before scanning.
        #
        # A BLE peripheral that is already connected stops advertising, so
        # `discover()` cannot see it -- and BlueZ keeps the link up after this
        # process exits. Restarting the server therefore scanned, found
        # nothing, and gave up while a perfectly good connection sat idle.
        # Connecting by address works whether or not the dock is advertising.
        # An address the owner pinned is the only one tried.
        candidates = [want_mac] if want_mac else [self.address] + self._known_addresses()
        for candidate in dict.fromkeys(c for c in candidates if c):
            log(f"trying {candidate} ...")
            if await self._attach(candidate):
                self.address = candidate
                break
            log(f"  {self.last_error}")          # never fail silently

            # bleak could not see it, because it insists on discovery and this
            # dock does not advertise once it has been connected and dropped.
            # Go around discovery: have BlueZ open the link, then attach to the
            # D-Bus object BlueZ already has.
            log(f"  asking BlueZ to connect {candidate} directly ...")
            self._bluez_connect(candidate)
            path = self._dbus_path(candidate)
            if path:
                log(f"  attaching via {path}")
                if await self._attach_by_path(candidate, path):
                    self.address = candidate
                    log("  attached through BlueZ's existing device object")
                    break
                log(f"  {self.last_error}")
            else:
                log("  BlueZ has no device object for it")
        else:
            try:
                found = await BleakScanner.discover(timeout=SCAN_TIMEOUT)
            except Exception as e:
                self.last_error = f"BLE scan failed: {e}"
                return False

            address = None
            for d in found:
                if want_mac and d.address.lower() == want_mac:
                    address = d.address
                    break
                if not want_mac and self.proto.is_dock(d.name or ""):
                    address = d.address
                    break

            if address is None:
                # BlueZ caching the device is not the same as the device being
                # reachable: it keeps previously-seen addresses long after the
                # dock has dropped its link and stopped advertising.
                cached = "known to BlueZ but not advertising" \
                    if self._known_addresses() else "not known to BlueZ at all"
                self.last_error = (
                    f"no BLE device named {self.proto.name!r} is advertising "
                    f"({cached}). The dock stops advertising once it has been "
                    "connected and idle -- POWER CYCLE THE DOCK to wake its "
                    "radio, then this will find it. To target a specific "
                    "address, set it under Cooling dock -> Advanced."
                    if not want_mac else f"no BLE device at {self.pinned} is advertising")
                return False

            if not await self._attach(address):
                return False
            self.address = address
        self.connected = True
        self.connected_since = time.time()
        self.last_error = None
        self.unit = self._unit_name(self.address) or self.unit
        self._save_state()          # remember the address for next time
        log(f"connected to {self.address} ({self.unit or 'name unknown'})")

        await self._subscribe()

        # The follow loop waits for this: it would otherwise send what the
        # curves say mid-sequence, and the reapply send it again.
        async with self._sending():
            await self.initialise()
            await self._reapply()
        return True

    async def disconnect(self) -> None:
        """Let the dock go, at the user's word, and keep it let go -- across
        restarts too -- until reconnect(). Out of fill mode, and a pump a curve
        stopped started, first: as when the service stops."""
        self.held = True
        self._save_state()
        await self.cancel_prime()
        await self.pump_on_if_off("disconnecting")
        await self._drop()

    async def reconnect(self) -> bool:
        """Connect now, and lift a hold: if this attempt fails, the keepalive
        goes on trying."""
        await self.cancel_prime()
        await self._drop()
        ok = await self.connect()
        self.held = False
        self._save_state()
        self._released().set()
        return ok

    async def pin(self, pinned: str | None) -> None:
        """The owner's address for the dock (None: found by itself), kept
        across restarts. Connected elsewhere, the link lets that dock go --
        its pump on first, as on any disconnect -- and the keepalive comes
        back on the pinned one."""
        self.pinned = pinned
        self._save_state()
        log(f"address pinned to {pinned}" if pinned else "address no longer pinned")
        if pinned and self.connected and (self.address or "").upper() != pinned:
            await self.cancel_prime()
            await self.pump_on_if_off("moving to the pinned address")
            await self._drop()

    async def wait_released(self) -> None:
        """Until reconnect() lifts the hold."""
        ev = self._released()
        while self.held:
            ev.clear()
            await ev.wait()

    def _released(self) -> asyncio.Event:
        if self._release is None:                # made on the link's own loop
            self._release = asyncio.Event()
        return self._release

    async def _drop(self) -> None:
        if self.client is not None:
            try:
                await self.client.disconnect()
            except Exception:                    # noqa: BLE001 -- gone either way
                pass
        self._lost()

    async def _subscribe(self) -> None:
        """Hear what the dock sends, on this connection's client only."""
        self._link_gen += 1
        gen = self._link_gen

        def on_notify(sender, data: bytearray) -> None:
            if gen == self._link_gen:         # not an older connection's handler
                self._on_notify(sender, data)
        try:
            await self.client.start_notify(self.proto.rx_uuid, on_notify)
        except Exception as e:
            log(f"notifications unavailable: {e}")     # not fatal

    async def initialise(self) -> None:
        """The dock ignores commands until it has seen the init sequence.

        The framed commands go twice -- the first pass is unreliable on a cold
        connection -- but the trailing `sw` goes exactly ONCE.

        We originally sent it on both passes and the dock connected, accepted
        the init, and then ignored every fan and pump command. `sw` reads as
        *switch*: sending it a second time appears to toggle the dock back out
        of the mode the first one selected. LibreLPP sends `init_cmds` then
        `init_cmds[:-1]`, and that asymmetry is load-bearing, not an accident
        of how the loop was written.
        """
        for frame in self.proto.init_frames():
            await self.send(frame)
            await asyncio.sleep(0.1)
        await self.send(self.proto.init_trailer())
        await asyncio.sleep(0.1)

        await asyncio.sleep(0.5)

        for frame in self.proto.init_frames():   # no trailer this time
            await self.send(frame)
            await asyncio.sleep(0.1)
        self.fan, self.pump = self.proto.default_fan, self.proto.default_pump

    async def reapply(self) -> None:
        """Put the curves back onto a dock that just came up blank: what
        each says now, sent whatever was sent before."""
        async with self._sending():
            await self._reapply()

    async def _reapply(self) -> None:
        if self.light is not None:
            await self._send_light(self.light)
        self.follower = curves.Follower()
        if self.curves.fan is None and self.curves.pump is None:
            log(f"fan and pump the system's: left at {self.fan}%, {self.pump}")
            return
        await self._follow(force=True)

    # -- the curves ----------------------------------------------------------

    def read_temp(self) -> float | None:
        """The hotter of the CPU and GPU, or None (and why, in temp_error)."""
        try:
            src = reader("sensors")
            if src is None:
                raise OSError("this machine's temperatures can't be read")
            t = curves.hottest(src.sensors())
            if t is None:
                raise OSError("neither the CPU's nor the GPU's temperature reads")
        except Exception as e:                   # noqa: BLE001 -- never the loop
            if str(e) != self.temp_error:
                log(f"temperature: {e}; the dock stays as it is")
            self.temp_error = str(e)
            return None
        self.temp_error = None
        self.temp_c = t
        return t

    async def follow(self, force: bool = False) -> None:
        """Send the fan and the pump what their curves say now, those that
        are curves; only what changed, unless `force`."""
        async with self._sending():
            await self._follow(force)

    async def _follow(self, force: bool = False) -> None:
        if (not self.connected or self.priming is not None
                or (self.curves.fan is None and self.curves.pump is None)):
            return
        t = self.read_temp()
        if t is None:
            await self._pump_on_if_off("the temperature can't be read")
            return
        fan, pump = self.follower.targets(self.curves, t)
        if fan is not None and (force or fan != self.fan):
            if await self.send(self.proto.fan_frame(fan)):
                log(f"{t:.0f} °C: fan {self.fan}% -> {fan}%")
                self.fan = fan
            await asyncio.sleep(0.1)
        if pump is not None and (force or pump != self.pump):
            if await self.send(self.proto.pump_frame(pump)):
                log(f"{t:.0f} °C: pump {self.pump} -> {pump}")
                self.pump = pump

    async def pump_on_if_off(self, why: str) -> None:
        """A pump a curve stopped is started again (the dock's default) when
        nothing will be watching the temperature: it can't be read, or this
        is stopping. The curve takes over again once it can be followed."""
        async with self._sending():
            await self._pump_on_if_off(why)

    async def _pump_on_if_off(self, why: str) -> None:
        off = self.proto.pump_off
        if off is None or self.pump != off or not self.connected or self.priming is not None:
            return
        if await self.send(self.proto.pump_frame(self.proto.default_pump)):
            log(f"{why}: pump {off} -> {self.proto.default_pump}, not left {off} unwatched")
            self.pump = self.proto.default_pump
            self.follower.ref.pop(curves.PUMP, None)

    async def set_curves(self, req: dict) -> None:
        """Each of "fan" and "pump" in `req`: its curve, or None for the
        system's. CurveError, and nothing changed, if either is refused.

        One handed to the system is sent the dock's default once (what the
        connect sequence sets), so it runs as it would have on its own."""
        changes = {}
        if "fan" in req:
            raw = req["fan"]
            changes["fan"] = None if raw is None else curves.check_fan(raw, self.proto.fan_range)
        if "pump" in req:
            raw = req["pump"]
            changes["pump"] = None if raw is None else curves.check_pump(raw, self.proto.pump_modes, self.proto.pump_off)
        if not changes:
            raise curves.CurveError("nothing to set: give a fan or pump curve, or null")
        was = self.curves
        self.curves = dataclasses.replace(self.curves, **changes)
        self._save_state()
        if changes.get("pump") is not None:
            for mode in dict.fromkeys(p.value for p in changes["pump"].points):
                if mode in self.proto.pump_caution:
                    log(f"pump curve reaches {mode}: {self.proto.pump_caution[mode]}")
        for which in changes:
            self.follower.ref.pop(which, None)
        if not self.connected or self.priming is not None:
            return                    # in force on the connect, or when the fill ends
        async with self._sending():
            await self._hand_back(changes, was)
            await self._follow(force=True)

    async def _hand_back(self, changes: dict, was: DockCurves) -> None:
        """Each device just handed to the system is sent the dock's default once."""
        if "fan" in changes and changes["fan"] is None and was.fan is not None:
            if await self.send(self.proto.fan_frame(self.proto.default_fan)):
                self.fan = self.proto.default_fan
        if "pump" in changes and changes["pump"] is None and was.pump is not None:
            if await self.send(self.proto.pump_frame(self.proto.default_pump)):
                self.pump = self.proto.default_pump

    # -- the light -----------------------------------------------------------

    async def set_light(self, req: dict) -> None:
        """The light `req` asks for ("effect", and "color" for one): kept,
        and sent if the dock is connected; the connect sends it otherwise.
        One handed back to the system is sent the dock's default once.
        LightError, and nothing changed, if it's refused."""
        new = light.parse(req, self.proto.light_effects_of(self.unit))
        was, self.light = self.light, new
        self._save_state()
        if not self.connected:
            return
        target = new if new is not None else self.proto.default_light
        if target is not None and (new is not None or was is not None):
            async with self._sending():
                await self._send_light(target)

    async def _send_light(self, target: DockLight) -> None:
        try:
            frames = self.proto.light_frames(target, self.unit)
        except ValueError as e:
            log(f"light: {e}; left as it is")
            return
        for frame in frames:
            if not await self.send(frame):
                return
            log(self.proto.describe(frame))
            await asyncio.sleep(0.1)

    # -- the fill routine ------------------------------------------------------

    def start_prime(self) -> str | None:
        """Start the fill routine, as a task on this loop. None, or why not."""
        steps = self.proto.prime_steps()
        if not steps:
            return "this dock has no fill routine"
        if not self.connected:
            return "the dock isn't connected"
        if self.priming is not None:
            return "the fill routine is already running"
        self.priming = {"started": time.time(), "total_s": round(sum(s.hold_s for s in steps), 1)}
        self._prime_task = asyncio.create_task(self._prime(steps))
        return None

    async def _prime(self, steps: tuple[DockStep, ...]) -> None:
        log(f"fill routine: started, {self.priming['total_s']:.0f} s")
        outcome = "cancelled"
        try:
            for step in steps:
                if not await self.send(step.frame):
                    outcome = "stopped: the link dropped"
                    return
                await asyncio.sleep(step.hold_s)
            outcome = "done"
        finally:
            await self._end_prime()
            log(f"fill routine: {outcome}")

    async def _end_prime(self) -> None:
        """Out of fill mode, back to what the connect sequence sets, and the
        curves in force again."""
        async with self._sending():
            await self._leave_fill()

    async def _leave_fill(self) -> None:
        if self.connected:
            end = self.proto.prime_end()
            if end:
                await self.send(end)
                await asyncio.sleep(0.1)
            await self.send(self.proto.pump_frame(self.proto.default_pump))
            await asyncio.sleep(0.1)
            await self.send(self.proto.fan_frame(self.proto.default_fan))
            self.fan, self.pump = self.proto.default_fan, self.proto.default_pump
        self.priming = None
        if self.connected:
            await self._reapply()

    async def cancel_prime(self) -> bool:
        """Stop the fill routine, if it runs, and wait for it to end."""
        task = self._prime_task
        if task is None or task.done():
            return False
        task.cancel()
        await asyncio.wait({task})
        return True

    def status(self) -> dict:
        priming = None
        if self.priming is not None:
            elapsed = min(time.time() - self.priming["started"], self.priming["total_s"])
            priming = {"elapsed_s": round(elapsed, 1), "total_s": self.priming["total_s"]}
        return {
            "present": self.connected,
            "held": self.held,
            "address": self.address,
            "pinned": self.pinned,
            "fan": self.fan,
            "pump": self.pump,
            "pump_modes": list(self.proto.pump_modes),
            "pump_volts": dict(self.proto.pump_volts),
            "pump_off": self.proto.pump_off,
            "pump_caution": dict(self.proto.pump_caution),
            "fan_range": list(self.proto.fan_range),
            # Each the system's (None) or its curve.
            "fan_curve": curves.as_dict(self.curves.fan),
            "pump_curve": curves.as_dict(self.curves.pump),
            "defaults": {"fan": self.proto.default_fan, "pump": self.proto.default_pump,
                         "fan_curve": curves.as_dict(curves.default_fan()),
                         "pump_curve": curves.as_dict(curves.default_pump(self.proto.pump_modes, self.proto.pump_off))},
            "limits": {"temp_min_c": curves.TEMP_MIN_C, "temp_max_c": curves.TEMP_MAX_C,
                       "max_points": curves.MAX_POINTS,
                       "hysteresis_max_c": curves.HYSTERESIS_MAX_C,
                       "pump_off_max_c": curves.PUMP_OFF_MAX_C},
            "temp_c": self.temp_c,
            "temp_error": self.temp_error,
            "uptime": round(time.time() - self.connected_since, 1)
                      if self.connected_since else None,
            "last_error": self.last_error,
            "last_notification": self.last_notification,
            "notifications": self.notifications,
            # The dock's flow meter: True flowing, False not, None no report yet.
            "flow": self.flow,
            "flow_since": self.flow_since,
            "can_prime": bool(self.proto.prime_steps()),
            # The light: the system's, off or an effect; what it may be.
            "light": light.as_dict(self.light),
            "light_effects": [dataclasses.asdict(e) for e in self.proto.light_effects_of(self.unit)],
            "unit": self.unit,
            "light_default": (light.as_dict(self.proto.default_light)
                              if self.proto.default_light else None),
            "priming": priming,
            # The transport cannot confirm a write, so these values are what we
            # asked for, not what the dock reports. Say so where the UI can see it.
            "verified": False,
        }


async def dispatch(dock: DockLink, req: dict) -> dict:
    op = req.get("op")

    if op == "status":
        return {"ok": True, **dock.status()}

    if op == "reconnect":
        ok = await dock.reconnect()
        return {"ok": ok, **dock.status()}

    if op == "disconnect":
        await dock.disconnect()
        return {"ok": True, **dock.status()}

    if op == "curves":
        # Saved whether the dock is connected or not: it's intent, put in
        # force on the next connect.
        try:
            await dock.set_curves(req)
        except curves.CurveError as e:
            return {"ok": False, "error": str(e), **dock.status()}
        return {"ok": True, **dock.status()}

    if op == "light":
        try:
            await dock.set_light(req)
        except light.LightError as e:
            return {"ok": False, "error": str(e), **dock.status()}
        return {"ok": True, **dock.status()}

    if op == "address":
        try:
            await dock.pin(parse_address(req.get("address")))
        except AddressError as e:
            return {"ok": False, "error": str(e), **dock.status()}
        return {"ok": True, **dock.status()}

    if op == "prime":
        why = dock.start_prime()
        return {"ok": why is None, **({"error": why} if why else {}), **dock.status()}

    if op == "prime_cancel":
        stopped = await dock.cancel_prime()
        return {"ok": stopped, **({} if stopped else {"error": "the fill routine isn't running"}),
                **dock.status()}

    return {"ok": False, "error": f"unknown op {op!r}"}


async def keepalive(dock: DockLink) -> None:
    """Poll, and rebuild the link when it drops -- unless the user let it go.

    The dock goes quiet rather than erroring when it wanders out of range, so
    a periodic status frame is the only thing that notices.
    """
    delay_idx = 0
    while True:
        if dock.held:
            await dock.wait_released()
            delay_idx = 0
            continue
        if dock.connected:
            delay_idx = 0
            await dock.send(dock.proto.status_frame())
            await asyncio.sleep(KEEPALIVE_SECONDS)
            continue

        wait = RECONNECT_BACKOFF[min(delay_idx, len(RECONNECT_BACKOFF) - 1)]
        if await dock.connect():
            continue
        log(f"{dock.last_error} -- retrying in {wait}s")
        delay_idx += 1
        await asyncio.sleep(wait)


async def follow(dock: DockLink) -> None:
    """Keep the dock on its curves as the temperature moves."""
    while True:
        await asyncio.sleep(FOLLOW_SECONDS)
        try:
            await dock.follow()
        except Exception as e:                   # noqa: BLE001 -- never the loop
            log(f"following the curves: {e}")


class DockService(Service):
    """The dock's link, on its own thread and asyncio loop."""

    name = "dock"

    def __init__(self) -> None:
        self.dock: DockLink | None = None
        self.why: str | None = None           # why there's no link, when there isn't
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._main: asyncio.Task | None = None
        self._ready = threading.Event()

    def start(self) -> None:
        if os.environ.get("OPENCHASSIS_DOCK", "").strip().lower() in OFF_VALUES:
            self.why = "turned off (OPENCHASSIS_DOCK=off in the server's environment)"
            _log.info("dock: %s", self.why)
            return
        proto = machine.peripherals().dock
        if proto is None:
            self.why = "this machine has no dock in config/"
            return
        try:
            import bleak      # noqa: F401
        except ImportError:
            # The server runs as root, so bleak must be importable BY ROOT. A
            # --user pip install is invisible here (DESIGN.md §4.4). The
            # remedy text lives in engine.support.deps so this and the
            # installer can't drift apart.
            from engine.support.deps import remedy
            self.why = "bleak is not importable by root: " + remedy("bleak")
            _log.warning("dock: %s", self.why)
            return
        self.dock = DockLink(proto)
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run, name="dock", daemon=True)
        self._thread.start()

    @property
    def linked(self) -> bool:
        """Is the link's loop running (connected to the dock or looking)?"""
        return self._thread is not None and self._thread.is_alive()

    def _run(self) -> None:
        assert self._loop is not None
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(self._serve())
        except asyncio.CancelledError:
            pass
        except Exception as e:                    # noqa: BLE001
            self.why = f"the link stopped: {e}"
            _log.exception("dock: %s", self.why)
        finally:
            self._loop.close()

    async def _serve(self) -> None:
        dock = self.dock
        assert dock is not None
        self._main = asyncio.current_task()
        self._ready.set()
        tasks = [asyncio.create_task(keepalive(dock)), asyncio.create_task(follow(dock))]
        try:
            await asyncio.gather(*tasks)
        finally:
            for task in tasks:
                task.cancel()
            try:
                await dock.cancel_prime()      # out of fill mode, curves back
            except Exception:                    # noqa: BLE001
                pass
            # A stopped pump isn't left stopped with nothing watching.
            try:
                await dock.pump_on_if_off("stopping")
            except Exception:                    # noqa: BLE001
                pass
            if dock.client is not None:
                try:
                    await dock.client.disconnect()
                except Exception:                # noqa: BLE001
                    pass

    def call(self, request: dict, timeout: float = 12.0) -> dict:
        """One request (dispatch's ops), run on the link's loop. With no
        link, says why, as "running": False: the UI hides the section."""
        if not self.linked or self._loop is None or self.dock is None:
            return {"ok": False, "running": False,
                    "error": self.why or "the dock service isn't running"}
        fut = asyncio.run_coroutine_threadsafe(dispatch(self.dock, request), self._loop)
        try:
            reply = fut.result(timeout)
        except concurrent.futures.TimeoutError:
            fut.cancel()
            return {"ok": False, "running": True,
                    "error": f"the dock's link didn't answer in {timeout:.0f} s"}
        except Exception as e:                   # noqa: BLE001
            return {"ok": False, "running": True, "error": str(e)}
        return {"running": True, **reply}

    def stop(self, timeout: float = 10.0) -> None:
        if not self.linked or self._loop is None:
            return
        if self._ready.wait(2.0) and self._main is not None:
            self._loop.call_soon_threadsafe(self._main.cancel)
        assert self._thread is not None
        self._thread.join(timeout)
        if self._thread.is_alive():
            _log.warning("dock: the link didn't stop in %.0f s", timeout)

    def status(self) -> dict:
        d = self.dock
        return {"linked": self.linked, "why": self.why,
                "connected": bool(d and d.connected),
                "address": d.address if d else None}
