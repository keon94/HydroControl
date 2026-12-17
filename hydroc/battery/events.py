# SPDX-License-Identifier: MIT
"""
hydroc.battery.events — on mains or on battery.

    power_source.state        "ac" | "battery" | None (can't tell)

The kernel's power_supply class is the source, on every machine: each
supply has a `type` (Mains, USB, Battery, ...) and, for the ones that feed
the machine, `online`. A change sends a uevent from that subsystem, which
is all the hub needs to know to read them again. USB-C counts as mains:
a machine charging over USB-C is plugged in (hydroc.battery.dimming).

Subscribers: Power Saver and battery lighting (hydroc-server's
PowerWatcher), and the preset chosen for AC or battery, if one is.
"""

from __future__ import annotations

from vendors.compat import override

from hydroc.battery import dimming
from hydroc.core.events import Watch

AC = "ac"
BATTERY = "battery"


def source(ext: bool | None) -> str | None:
    """on_external_power()'s answer, as a state."""
    return None if ext is None else (AC if ext else BATTERY)


class PowerSource(Watch[str]):
    name = "power source"
    subsystems = ("power_supply",)

    def __init__(self, root: str = dimming.SUPPLIES) -> None:
        super().__init__()
        self.root = root

    @override
    def read(self) -> str | None:
        return source(dimming.on_external_power(self.root))


power_source = PowerSource()
