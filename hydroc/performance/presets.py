# SPDX-License-Identifier: MIT
"""
hydroc.performance.presets — named power settings the app offers.

A preset is Custom with numbers chosen here, unlike the machine's own modes
(hydroc.performance.modes), which hand control to the firmware. Its numbers
come from the variant's `defaults.presets` in config/, and it is offered only
on a machine whose class lets the engine set power limits. No machine does
today, so the list is empty everywhere; the mechanism is kept for the one
that does.

A preset is applied through the same verified path as any other change, and
which one is active is read back off the hardware, never remembered.
"""

from __future__ import annotations

from hydroc.performance.models import Preset

CUSTOM = "custom"
CAPABILITY = "power_limits"

# How a preset in config/ names a setting, and the profile key it sets.
SETTING = {"pl1": "cpu_pl1", "pl2": "cpu_pl2", "pl4": "cpu_pl4",
           "gpu_ctgp_offset": "gpu_ctgp_offset"}


def available(machine) -> list[Preset]:
    """The machine's presets, in the order the button walks them: the order
    config/ lists them in. Empty without the capability."""
    if machine is None or not machine.supports(CAPABILITY):
        return []
    table = (machine.data.data.get("defaults") or {}).get("presets") or {}
    return [Preset(pid, p["label"], p["description"],
                   {SETTING[k]: v for k, v in p.items() if k in SETTING})
            for pid, p in table.items()]


def match(machine, state: dict) -> str:
    """Which preset the hardware matches now, or CUSTOM."""
    for p in available(machine):
        if all(state.get(k) == v for k, v in p.settings.items()):
            return p.id
    return CUSTOM


def settings_for(machine, name: str) -> dict | None:
    for p in available(machine):
        if p.id == name:
            return dict(p.settings)
    return None


def next_in_cycle(machine, current: str) -> str | None:
    """Advance the button. Anything unrecognised starts the cycle over;
    None without presets."""
    cycle = [p.id for p in available(machine)]
    if not cycle:
        return None
    if current not in cycle:
        return cycle[0]
    return cycle[(cycle.index(current) + 1) % len(cycle)]


def describe(machine) -> list[dict]:
    """Preset list for the UI, in cycle order."""
    return [{"id": p.id, "name": p.label, "desc": p.description,
             "settings": p.settings} for p in available(machine)]
