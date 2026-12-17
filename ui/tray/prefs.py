# SPDX-License-Identifier: MIT
"""
ui.tray.prefs — what the tray shows, kept per user in
~/.config/hydroc/tray.json: the figures in its tooltip.

The default leaves out the GPU's figures: reading them asks the driver, and
asking can keep a sleeping dGPU awake on battery. One that can't be read is
the default.
"""

from __future__ import annotations

import json
import logging
import os

from hydroc.core.files import write_json
from ui.tray.models import TrayPrefs

log = logging.getLogger("hydroc.tray")

GPU_NEED = "gpu"                     # a figure's `needs` when it asks the GPU (/api/stats/catalog)


def path() -> str:
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "hydroc", "tray.json")


def load() -> TrayPrefs:
    try:
        with open(path()) as f:
            items = json.load(f).get("items")
    except (OSError, ValueError, AttributeError):
        return TrayPrefs()
    ok = isinstance(items, list) and all(isinstance(i, str) for i in items)
    return TrayPrefs(items=items if ok else None)


def save(prefs: TrayPrefs) -> None:
    try:
        write_json(path(), {"items": prefs.items})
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
