# SPDX-License-Identifier: MIT
"""
engine.server.models.battery — battery lighting and Power Saver.
"""

from __future__ import annotations

from engine.server.models.base import ApiModel, Request, Running
from engine.server.models.system import EventsHub


class Watcher(Running):
    """What follows the power source, with the events hub under it."""

    events: EventsHub


class ModeChoice(Request):
    mode: str


class LightingRun(ApiModel):
    """What battery lighting did: whether it changed the lights, to which
    mode, and how; or why it couldn't tell."""

    changed: bool
    mode: str | None = None
    reason: str | None = None
    actions: list[str] | None = None


class BatteryLighting(ApiModel):
    """The setting and its choices, whether on battery (None: unknown), the
    watcher, the mode in force and the keyboard level kept to put back."""

    mode: str
    modes: list[str]
    on_battery: bool | None = None
    watcher: Watcher
    applied: str | None = None
    keyboard_saved: int | None = None


class BatteryLightingSet(BatteryLighting):
    ok: bool
    error: str | None = None
    result: LightingRun | None = None


class SaverRun(ApiModel):
    """What Power Saver last did on engaging or releasing."""

    changed: bool
    active: bool
    reason: str | None = None
    actions: list[str] | None = None
    errors: list[str] | None = None


class Rtx(ApiModel):
    """The discrete GPU: its runtime PM state, how long awake and, while
    it is, why: whether the driver lets it sleep (runtime_d3), the displays
    lit on it, and the processes holding it open."""

    present: bool
    state: str | None = None
    awake_s: int | None = None
    runtime_d3: bool | None = None
    displays: list[str] | None = None
    holders: list[str] | None = None


class PowerSaver(ApiModel):
    """The setting and its choices, whether it's wanted and engaged, what
    it changed (brightness capped, the power profile it replaced), its last
    run, the panel's refresh rate and its targets, the watcher and the GPU."""

    mode: str
    modes: list[str]
    on_battery: bool | None = None
    wanted: bool
    active: bool
    brightness_capped: bool
    ppd_changed: str | None = None
    last: SaverRun | None = None
    panel_hz: float | None = None
    panel_hz_target: int
    brightness_cap_pct: int
    watcher: Watcher
    rtx: Rtx


class PowerSaverSet(PowerSaver):
    ok: bool
