# SPDX-License-Identifier: MIT
"""
hydroc.lpp.daemon — sidecar daemon owning the Bluetooth LE link to the LPP dock.

Why this is a separate process rather than part of `hydroc.server`:

  * BLE is async. `bleak` requires an asyncio loop; the HTTP bridge is a
    synchronous ThreadingHTTPServer holding the EC lock. Marrying them would
    put a reconnect backoff in the same process as EC access.
  * The dock is optional hardware. Most owners do not have one, and `bleak`
    should not become a hard import for a machine that will never use it.
  * One owner per device. A single process holds the BLE connection, the same
    rule the chin bar follows (DESIGN.md §6, "One owner per device").

The UI reaches it through `hydroc.server`, which proxies /api/lpp/* to the
Unix socket below. If this daemon is not running, the UI hides the section --
that is the whole failure mode, and nothing else degrades.

    sudo python3 -m hydroc.lpp.daemon

What the dock advertises as and the frames it takes come from config/ and
vendors/, as this machine's DockAdapter (machine.peripherals().dock); a
machine with none in config/ has no dock to look for.

The fan and the pump are each the system's or a curve (hydroc.lpp.curves).
The system's: nothing is sent after the connect sequence, so the dock runs
at what that sets, or at what other software tells it. A curve: every
FOLLOW_SECONDS the hotter of the CPU and GPU is read, and the fan or pump
is sent what its curve says, when that changes.

Protocol credit: LibreLPP (https://github.com/Sebastian-Alexis/LibreLPP, MIT,
Copyright (c) 2024 sra). See vendors/brands/eluktronics/lpp.py.
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import signal
import os
import socket
import subprocess
import sys
import time

from vendors.protocols import DockAdapter

from hydroc.core import machine
from hydroc.core.hardware import reader
from hydroc.lpp import curves
from hydroc.lpp.models import DockCurves

SOCKET_PATH = "/run/hydroc/lpp.sock"
STATE_PATH = "/etc/hydroc/lpp.json"

SCAN_TIMEOUT = 8.0
KEEPALIVE_SECONDS = 30.0
FOLLOW_SECONDS = 2.0                         # how often a curve reads the temperature
RECONNECT_BACKOFF = (2, 5, 10, 20, 30, 60)   # seconds, then repeats the last


def log(msg: str) -> None:
    print(f"lppd: {msg}", flush=True)


class DockLink:
    """The BLE link and the intent we want the dock to be in.

    The dock forgets its settings when it loses power, exactly like the EC
    forgets its power limits -- so the state file here is *intent*, and it is
    re-sent on every successful connect. That is the same split the rest of
    the project draws between a saved profile and live hardware.
    """

    def __init__(self, proto: DockAdapter) -> None:
        self.proto = proto
        self.client = None
        self.connected = False
        self.address: str | None = None
        # What the dock was last sent, the connect sequence's included.
        self.fan: int = proto.default_fan
        self.pump: str = proto.default_pump
        self.curves = DockCurves()               # both the system's
        self.follower = curves.Follower()
        self.temp_c: float | None = None         # the hotter of CPU and GPU, last read
        self.temp_error: str | None = None
        self.last_error: str | None = None
        self.last_notification: str | None = None
        self.notifications: list[dict] = []      # ring buffer, newest last
        self.connected_since: float | None = None
        self._load_state()

    # -- intent ------------------------------------------------------------

    def _load_state(self) -> None:
        try:
            with open(STATE_PATH) as fh:
                saved = json.load(fh)
        except (OSError, ValueError):
            return
        addr = saved.get("address")
        if isinstance(addr, str) and addr:
            self.address = addr
        # A file from before the curves holds a fixed fan and pump: each is
        # read as a flat curve, so the dock runs as it did.
        self.curves, problems = curves.from_state(
            saved, self.proto.fan_range, self.proto.pump_modes, self.proto.pump_mode_of,
            self.proto.pump_off)
        for p in problems:
            log(f"{STATE_PATH}: {p}; left to the system")

    def _save_state(self) -> None:
        try:
            os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
            tmp = STATE_PATH + ".tmp"
            with open(tmp, "w") as fh:
                json.dump({"address": self.address, **curves.to_state(self.curves)},
                          fh, indent=2)
                fh.write("\n")
            os.replace(tmp, STATE_PATH)        # never leave a half-written file
        except OSError as e:
            log(f"could not save state: {e}")

    # -- transport ---------------------------------------------------------

    def _on_disconnect(self, _client) -> None:
        log("disconnected")
        self.connected = False
        self.connected_since = None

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
        been connected and then disconnected -- which made every sidecar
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

        Covers the case this daemon cannot otherwise reach: a dock that is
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

        want_mac = os.environ.get("HYDROC_LPP_MAC", "").strip().lower()

        # Try a known address FIRST, before scanning.
        #
        # A BLE peripheral that is already connected stops advertising, so
        # `discover()` cannot see it -- and BlueZ keeps the link up after this
        # daemon exits. Restarting the sidecar therefore scanned, found
        # nothing, and gave up while a perfectly good connection sat idle.
        # Connecting by address works whether or not the dock is advertising.
        candidates = [want_mac or None, self.address] + self._known_addresses()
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
                    "radio, then this will find it. Set HYDROC_LPP_MAC to "
                    "target a specific address."
                    if not want_mac else f"no BLE device at {want_mac}")
                return False

            if not await self._attach(address):
                return False
            self.address = address
        self.connected = True
        self.connected_since = time.time()
        self.last_error = None
        self._save_state()          # remember the address for next time
        log(f"connected to {self.address}")

        try:
            await self.client.start_notify(self.proto.rx_uuid, self._on_notify)
        except Exception as e:
            log(f"notifications unavailable: {e}")     # not fatal

        await self.initialise()
        await self.reapply()
        return True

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
        self.follower = curves.Follower()
        if self.curves.fan is None and self.curves.pump is None:
            log(f"fan and pump the system's: left at {self.fan}%, {self.pump}")
            return
        await self.follow(force=True)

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
        if not self.connected or (self.curves.fan is None and self.curves.pump is None):
            return
        t = self.read_temp()
        if t is None:
            await self.pump_on_if_off("the temperature can't be read")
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
        off = self.proto.pump_off
        if off is None or self.pump != off or not self.connected:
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
        for which in changes:
            self.follower.ref.pop(which, None)
        if not self.connected:
            return
        if "fan" in changes and changes["fan"] is None and was.fan is not None:
            if await self.send(self.proto.fan_frame(self.proto.default_fan)):
                self.fan = self.proto.default_fan
        if "pump" in changes and changes["pump"] is None and was.pump is not None:
            if await self.send(self.proto.pump_frame(self.proto.default_pump)):
                self.pump = self.proto.default_pump
        await self.follow(force=True)

    def status(self) -> dict:
        return {
            "present": self.connected,
            "address": self.address,
            "fan": self.fan,
            "pump": self.pump,
            "pump_modes": list(self.proto.pump_modes),
            "pump_volts": dict(self.proto.pump_volts),
            "pump_off": self.proto.pump_off,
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
            # The transport cannot confirm a write, so these values are what we
            # asked for, not what the dock reports. Say so where the UI can see it.
            "verified": False,
        }


async def handle(dock: DockLink, reader: asyncio.StreamReader,
                 writer: asyncio.StreamWriter) -> None:
    try:
        line = await asyncio.wait_for(reader.readline(), timeout=5.0)
        if not line:
            return
        try:
            req = json.loads(line)
        except ValueError:
            reply = {"ok": False, "error": "malformed JSON"}
        else:
            reply = await dispatch(dock, req)
        writer.write((json.dumps(reply) + "\n").encode())
        await writer.drain()
    except (asyncio.TimeoutError, ConnectionError):
        pass
    finally:
        writer.close()


async def dispatch(dock: DockLink, req: dict) -> dict:
    op = req.get("op")

    if op == "status":
        return {"ok": True, **dock.status()}

    if op == "reconnect":
        if dock.client is not None:
            try:
                await dock.client.disconnect()
            except Exception:
                pass
        dock.connected = False
        ok = await dock.connect()
        return {"ok": ok, **dock.status()}

    if op == "curves":
        # Saved whether the dock is connected or not: it's intent, put in
        # force on the next connect.
        try:
            await dock.set_curves(req)
        except curves.CurveError as e:
            return {"ok": False, "error": str(e), **dock.status()}
        return {"ok": True, **dock.status()}

    return {"ok": False, "error": f"unknown op {op!r}"}


async def keepalive(dock: DockLink) -> None:
    """Poll, and rebuild the link when it drops.

    The dock goes quiet rather than erroring when it wanders out of range, so
    a periodic status frame is the only thing that notices.
    """
    delay_idx = 0
    while True:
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


async def serve() -> int:
    try:
        import bleak      # noqa: F401
    except ImportError:
        # This runs as root under systemd, so bleak must be importable BY ROOT.
        # A --user pip install is invisible here -- the same trap that made the
        # keyboard library look missing (DESIGN.md §4.4). The remedy text lives
        # in hydroc.support.deps so this and the installer cannot drift apart again.
        from hydroc.support.deps import remedy
        print("lppd: bleak is not importable by root -- LPP control unavailable.\n"
              "      " + remedy("bleak").replace("\n", "\n      "),
              file=sys.stderr)
        return 1

    proto = machine.peripherals().dock
    if proto is None:
        # Not a failure: exiting 0 keeps Restart=on-failure from retrying
        # every ten seconds on a machine that will never have one.
        print("lppd: this machine has no dock in config/ -- nothing to look for",
              file=sys.stderr)
        return 0
    dock = DockLink(proto)

    os.makedirs(os.path.dirname(SOCKET_PATH), exist_ok=True)
    if os.path.exists(SOCKET_PATH):
        # Is it stale, or is another sidecar alive on it? Unlinking blindly
        # let a hand-started copy silently steal the socket from the systemd
        # one -- both then held BLE connections, and killing the terminal took
        # the socket with it while the service kept running, unreachable.
        # One owner per device, and that has to include ourselves.
        probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        probe.settimeout(1.0)
        try:
            probe.connect(SOCKET_PATH)
        except OSError:
            os.unlink(SOCKET_PATH)      # genuinely stale
        else:
            probe.close()
            print(f"lppd: another sidecar is already running on {SOCKET_PATH}.\n"
                  "      Only one may hold the dock. If that is the service:\n"
                  "        sudo systemctl status hydroc-lpp\n"
                  "      To take over deliberately:\n"
                  "        sudo systemctl stop hydroc-lpp", file=sys.stderr)
            return 1
        finally:
            probe.close()
    server = await asyncio.start_unix_server(
        lambda r, w: handle(dock, r, w), path=SOCKET_PATH)
    os.chmod(SOCKET_PATH, 0o660)
    log(f"listening on {SOCKET_PATH}")

    tasks = [asyncio.create_task(keepalive(dock)), asyncio.create_task(follow(dock))]
    # systemd stops this with SIGTERM: cancel, so the finally below runs and
    # a stopped pump isn't left stopped with nothing watching.
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, asyncio.current_task().cancel)
    try:
        async with server:
            await server.serve_forever()
    finally:
        for task in tasks:
            task.cancel()
        try:
            await dock.pump_on_if_off("stopping")
        except Exception:                    # noqa: BLE001
            pass
        if dock.client is not None:
            try:
                await dock.client.disconnect()
            except Exception:
                pass
        if os.path.exists(SOCKET_PATH):
            os.unlink(SOCKET_PATH)
    return 0


def main() -> int:
    if os.geteuid() != 0:
        print("lppd: must run as root (it binds a socket in /run/hydroc)",
              file=sys.stderr)
        return 1
    try:
        return asyncio.run(serve())
    except (KeyboardInterrupt, asyncio.CancelledError):
        log("stopped")
        return 0


if __name__ == "__main__":
    sys.exit(main())
