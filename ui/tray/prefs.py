# SPDX-License-Identifier: MIT
"""
ui.tray.prefs — what the tray shows, kept in the user's store (its
"tray" section; ~/.config/hydroc/tray.json before): the figures in its
tooltip.

The default leaves out the GPU's figures: reading them asks the driver, and
asking can keep a sleeping dGPU awake on battery. One that can't be read is
the default.
"""

from __future__ import annotations

import logging

from hydroc.storage import consts_storage, stores
from hydroc.storage.base import Section
from ui.tray.models import TrayPrefs

log = logging.getLogger("hydroc.tray")

GPU_NEED = "gpu"                     # a figure's `needs` when it asks the GPU (/api/stats/catalog)
SECTION = "tray"


def open_prefs() -> Section:
    """The tray's section of this user's store."""
    return stores.open_user_section(
        SECTION, legacy=stores.user_config_path(consts_storage.LEGACY_TRAY))


def load(kept: Section | None = None) -> TrayPrefs:
    """The choices kept; the default if none are, or they can't be read."""
    try:
        items = (kept or open_prefs()).read().get("items")
    except OSError as e:
        log.warning("tray: choices not read: %s", e)
        return TrayPrefs()
    ok = isinstance(items, list) and all(isinstance(i, str) for i in items)
    return TrayPrefs(items=items if ok else None)


def save(prefs: TrayPrefs, kept: Section | None = None) -> None:
    try:
        (kept or open_prefs()).write({"items": prefs.items})
    except OSError as e:
        log.warning("tray: choices not kept: %s", e)


def shown(prefs: TrayPrefs, catalog: list[dict]) -> list[str]:
    """The figures in the tooltip, in the catalogue's order."""
    if prefs.items is None:
        return [s["id"] for s in catalog if s.get("needs") != GPU_NEED]
    return [s["id"] for s in catalog if s["id"] in prefs.items]


def toggled(prefs: TrayPrefs, catalog: list[dict], sid: str) -> TrayPrefs:
    """The choice with `sid` shown if it wasn't, hidden if it was."""
    now = shown(prefs, catalog)
    return TrayPrefs(items=[i for i in now if i != sid] if sid in now else [*now, sid])
