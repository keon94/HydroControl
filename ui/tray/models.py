# SPDX-License-Identifier: MIT
"""The tray's records."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

CHECKMARK, RADIO = "checkmark", "radio"


@dataclass(frozen=True)
class MenuItem:
    """One entry of the tray's menu, as com.canonical.dbusmenu shows it.
    `toggle` is CHECKMARK or RADIO, with `on` its state; `children` make it
    a submenu; `separator` a line. `run` is what a click does."""
    label: str = ""
    enabled: bool = True
    toggle: str = ""
    on: bool = False
    children: tuple[MenuItem, ...] = ()
    separator: bool = False
    run: Callable[[], None] | None = None

    def properties(self) -> dict:
        """Its dbusmenu properties, as plain values. `enabled` is always
        sent, though true is the spec's default: Plasma, refreshing a menu,
        sets only the properties sent, so an entry greyed once (the service
        down, a mode refused on battery) would stay greyed."""
        if self.separator:
            return {"type": "separator"}
        props: dict = {"label": self.label.replace("_", "__"),   # "_" marks a mnemonic
                       "enabled": self.enabled}
        if self.toggle:
            props["toggle-type"] = self.toggle
            props["toggle-state"] = 1 if self.on else 0
        if self.children:
            props["children-display"] = "submenu"
        return props


SEPARATOR = MenuItem(separator=True)


@dataclass(frozen=True)
class Timeouts:
    """How long the tray waits for the daemon's answer, in seconds. A read
    is quick; a write is answered once it's done, and a preset (a mode, its
    fan tables) measured 8 s on the HYDROC-16 G2."""
    read: float = 3.0
    write: float = 30.0


@dataclass
class TrayPrefs:
    """What the tray shows, kept per user (~/.config/hydroc/tray.json):
    the figures in its tooltip, by id; None for the default set."""
    items: list[str] | None = None
