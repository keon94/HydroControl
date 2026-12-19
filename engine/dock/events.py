# SPDX-License-Identifier: MIT
"""
engine.dock.events — what cools the machine: its own fans, or the dock's.

    cooling.state       "air", or the dock's cooling ("water") while connected

The dock is a Bluetooth LE device, and a Bluetooth connection is a kernel
device: an adapter's link, /sys/class/bluetooth/hci0:512, added when the
connection is made and removed when it's lost. Its uevents (subsystem
"bluetooth") are the trigger. They don't say which device it is, so the
Watch asks BlueZ which devices are connected and the machine's dock
adapter (vendors/, from config/) whether one of them is its dock. A
machine with no dock in config/ is always on air.

Which cooling the dock gives, its label and its icon are the dock's data:
nothing here knows it is water. Air is the engine's: the machine's own
cooling, with nothing connected.

Subscribers: the presets (each has a setting for air and one for the
dock's cooling, and the one in force follows it).
"""

from __future__ import annotations

from vendors.compat import override
from vendors.models import Cooling
from vendors.protocols import DockAdapter

from engine.core.events import Watch
from engine.dock.state import open_state
from engine.storage.base import Section
from engine.support import bluez
from engine.support.models import BtDevice

AIR = Cooling("air", "Air", "💨")


def dock() -> DockAdapter | None:
    """This machine's dock, if config/ gives it one."""
    from engine.core import machine
    try:
        return machine.peripherals().dock
    except Exception:                                   # noqa: BLE001
        return None


def kinds(adapter: DockAdapter | None) -> list[Cooling]:
    """Every cooling this machine can be in: air, and the dock's if it has one."""
    return [AIR] + ([adapter.cooling] if adapter is not None else [])


def saved_address(kept: Section | None = None) -> str | None:
    """The address engine.dock.service last found the dock at, if any."""
    try:
        a = (kept or open_state()).read().get("address")
    except OSError:
        return None
    return a.upper() if isinstance(a, str) and a else None


def is_dock(adapter: DockAdapter, dev: BtDevice, address: str | None) -> bool:
    """The dock: the address the daemon found it at, or a name the dock's
    adapter recognises (before the daemon has ever found it)."""
    return (address is not None and dev.address.upper() == address) or \
        adapter.is_dock(dev.name)


class CoolingWatch(Watch[str]):
    name = "cooling"
    subsystems = ("bluetooth",)
    # BlueZ marks the device connected just after the kernel's link appears.
    settle = (0.5, 3.0)

    def __init__(self, adapter=dock, connected=bluez.connected,
                 address=saved_address) -> None:
        super().__init__()
        self._adapter, self._connected, self._address = adapter, connected, address

    @override
    def read(self) -> str:
        adapter = self._adapter()
        if adapter is None:
            return AIR.id
        addr = self._address()
        if any(is_dock(adapter, d, addr) for d in self._connected()):
            return adapter.cooling.id
        return AIR.id


cooling = CoolingWatch()
