# SPDX-License-Identifier: MIT
"""
hydroc.battery.supplies — what the machine runs on: mains, USB-C or battery.

    power_state()          "ac" | "usbc" | "battery" | None (can't tell)
    on_external_power()    True on mains or USB-C, False on battery, None

The kernel's power_supply class is the source, on every machine. A mains
supply (the brick) online is "ac". A USB-C supply online is "usbc" only
while the machine's battery isn't discharging: a USB-C partner can offer
power it doesn't give (a dock's 75 W the machine won't run on), and the
battery's status, from the firmware, is the only word on which way the
current flows; its current carries no sign. Charging, full or held at a
charge limit is "usbc"; discharging is "battery".
"""

from __future__ import annotations

import os

from hydroc.core.hardware import SUPPLIES, read_text

AC = "ac"
USBC = "usbc"
BATTERY = "battery"
NAMES = {AC: "AC", USBC: "USB-C", BATTERY: "battery"}   # for messages


def _read(root: str, name: str, attr: str) -> str | None:
    return read_text(os.path.join(root, name, attr))


def _is_machines_battery(root: str, name: str) -> bool:
    """A battery of the machine's own: not a mouse's or a keyboard's,
    which the kernel lists too, with the scope "Device"."""
    return _read(root, name, "type") == "Battery" and _read(root, name, "scope") != "Device"


def power_state(root: str = SUPPLIES) -> str | None:
    """"ac", "usbc" or "battery", by the module's rules; None if no mains
    or USB supply can be read."""
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return None
    online: dict[str, bool] = {}
    for n in names:
        kind = _read(root, n, "type")
        state = _read(root, n, "online") if kind in ("Mains", "USB") else None
        if state is not None:
            online[kind] = online.get(kind, False) or state == "1"
    if not online:
        return None
    if online.get("Mains"):
        return AC
    draining = any(_read(root, n, "status") == "Discharging"
                   for n in names if _is_machines_battery(root, n))
    return USBC if online.get("USB") and not draining else BATTERY


def on_external_power(root: str = SUPPLIES) -> bool | None:
    """True on mains or USB-C that powers the machine, False on battery,
    None if it can't be told."""
    state = power_state(root)
    return None if state is None else state != BATTERY
