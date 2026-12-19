# SPDX-License-Identifier: MIT
"""
engine.support.bluez — the Bluetooth devices BlueZ knows, and which are
connected.

Through `busctl` (systemd's, on every machine that runs these units) and
BlueZ's documented D-Bus API: ObjectManager.GetManagedObjects, each
org.bluez.Device1's Address, Name and Connected. No D-Bus library: the
daemon runs as root at boot, and every import is something that can fail.
"""

from __future__ import annotations

import json
import os
import subprocess

from engine.support.models import BtDevice

SYS_BLUETOOTH = "/sys/class/bluetooth"
TIMEOUT_S = 5


def links(root: str = SYS_BLUETOOTH) -> list[str]:
    """The kernel's live Bluetooth connections, "hci0:512": an adapter's
    name, a colon, the connection's handle. None connected, none here --
    and no need to ask BlueZ."""
    try:
        return sorted(n for n in os.listdir(root) if ":" in n)
    except OSError:
        return []


def parse(objects: dict) -> list[BtDevice]:
    """GetManagedObjects' answer (busctl --json), as devices."""
    out = []
    data = objects.get("data") or [{}]
    for _path, ifaces in (data[0] or {}).items():
        dev = ifaces.get("org.bluez.Device1")
        if not dev:
            continue

        def val(key, default):
            v = dev.get(key)
            return v.get("data", default) if isinstance(v, dict) else default
        out.append(BtDevice(str(val("Address", "")),
                            str(val("Name", "") or val("Alias", "")),
                            bool(val("Connected", False))))
    return out


def devices() -> list[BtDevice]:
    """Every device BlueZ knows. OSError if it can't be asked."""
    try:
        r = subprocess.run(
            ["busctl", "--system", "--json=short", "call", "org.bluez", "/",
             "org.freedesktop.DBus.ObjectManager", "GetManagedObjects"],
            capture_output=True, text=True, timeout=TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise OSError(f"BlueZ: {e}") from None
    if r.returncode != 0:
        raise OSError(f"BlueZ: {r.stderr.strip() or 'busctl failed'}")
    try:
        return parse(json.loads(r.stdout))
    except (ValueError, AttributeError, IndexError) as e:
        raise OSError(f"BlueZ: unreadable answer: {e}") from None


def connected() -> list[BtDevice]:
    """The devices connected now; none without asking BlueZ if the kernel
    has no connection at all."""
    if not links():
        return []
    return [d for d in devices() if d.connected]
