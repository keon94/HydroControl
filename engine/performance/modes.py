# SPDX-License-Identifier: MIT
"""
engine.performance.modes — the machine's own performance modes.

A mode hands control to the firmware: it picks its own power limits and fan
behaviour, and the profile LED follows it. Which modes a machine has, how
they are written and in what order its button walks them all come from its
variant in config/, through the machine's class (vendors/). This module only
asks.

`engine.performance.presets` builds on these: one built-in preset per mode,
with the CPU limits config/ gives the mode if any, and the user's, each a
mode with CPU and GPU power of their own.
"""

from __future__ import annotations

from engine.battery import supplies


def _modes(machine) -> list:
    if machine is None or not machine.supports("modes"):
        return []
    return machine.modes()


def describe(machine) -> list[dict]:
    """The machine's own modes for the UI, in the order its button walks.
    `name` is what to show, the icon and then the label; `cpu_power_w`,
    what the mode's built-in preset holds the CPU to (None: the firmware's)."""
    return [{"id": m.id, "name": f"{m.icon} {m.label}" if m.icon else m.label,
             "label": m.label, "icon": m.icon, "desc": m.description,
             "refused_on": list(m.refused_on), "cpu_power_w": m.cpu_power_w}
            for m in _modes(machine)]


def refusal(machine, mode_id: str | None, source: str | None) -> str | None:
    """Why the firmware won't take mode `mode_id` on power `source`, or
    None if it will, or the source isn't known."""
    for m in _modes(machine):
        if m.id == mode_id and source in m.refused_on:
            return (f"{m.label} can't be used on {supplies.NAMES[source]}: "
                    f"the firmware keeps the mode it's in")
    return None


def ids(machine) -> list[str]:
    return [m.id for m in _modes(machine)]


def next_in_cycle(machine, current: str | None) -> str | None:
    """Advance the profile button: the mode after `current`, in the
    machine's own order. Anything else starts the cycle over; None on a
    machine without modes."""
    cycle = ids(machine)
    if not cycle:
        return None
    if current not in cycle:
        return cycle[0]
    return cycle[(cycle.index(current) + 1) % len(cycle)]
