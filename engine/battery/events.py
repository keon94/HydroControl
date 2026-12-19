# SPDX-License-Identifier: MIT
"""
engine.battery.events — on mains, on USB-C or on battery.

    power_source.state        "ac" | "usbc" | "battery" | None (can't tell)

The kernel's power_supply class is the source, on every machine, read by
engine.battery.supplies: the brick is "ac"; USB-C is "usbc" while the
battery isn't discharging, else "battery". A plug, an unplug, or the
battery starting or stopping to charge sends a uevent from that
subsystem, which is all the hub needs to know to read them again.

Subscribers: Power Saver and battery lighting (openchassis-server's
PowerWatcher), and the preset chosen for each source, if one is.
"""

from __future__ import annotations

from vendors.compat import override

from engine.battery import supplies
from engine.battery.supplies import AC, BATTERY, USBC
from engine.core.events import Watch

__all__ = ["AC", "BATTERY", "USBC", "PowerSource", "power_source"]


class PowerSource(Watch[str]):
    name = "power source"
    subsystems = ("power_supply",)

    def __init__(self, root: str = supplies.SUPPLIES) -> None:
        super().__init__()
        self.root = root

    @override
    def read(self) -> str | None:
        return supplies.power_state(self.root)


power_source = PowerSource()
