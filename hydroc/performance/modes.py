# SPDX-License-Identifier: MIT
"""
hydroc.performance.modes — the machine's own performance modes.

A mode hands control to the firmware: it picks its own power limits and fan
behaviour, and the profile LED follows it. Which modes a machine has, how
they are written and in what order its button walks them all come from its
variant in config/, through the machine's class (vendors/). This module only
asks.

Different from `hydroc.performance.presets`, which are Custom with numbers
chosen here, on a machine that lets the engine set power limits.
"""

from __future__ import annotations


def _modes(machine) -> list:
    if machine is None or not machine.supports("modes"):
        return []
    return machine.modes()


def describe(machine) -> list[dict]:
    """The machine's own modes for the UI, in the order its button walks."""
    return [{"id": m.id, "name": m.label, "desc": m.description}
            for m in _modes(machine)]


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
