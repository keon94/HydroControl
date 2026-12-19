# SPDX-License-Identifier: MIT
"""The dock's light, as the user asks for it: the system's (None: left as
the connect sequence sets it, nothing more sent), off, or one of the dock's
effects in a colour. Read from a request or the saved state, and back."""

from __future__ import annotations

from collections.abc import Sequence

from vendors.models import DockLight, DockLightEffect

SYSTEM = "system"
OFF = "off"


class LightError(ValueError):
    """A light the dock can't be set to, and why."""


def parse(req: dict, effects: Sequence[DockLightEffect]) -> DockLight | None:
    """`req`'s "effect" ("system", "off" or one of `effects`) and "color"
    ("#RRGGBB", for an effect) as a DockLight, or None for the system's.
    LightError if it isn't one."""
    if not effects:
        raise LightError("this dock has no light")
    effect = req.get("effect")
    if effect == SYSTEM:
        return None
    if effect == OFF:
        return DockLight(None)
    names = [e.name for e in effects]
    if effect not in names:
        raise LightError(f"unknown light effect {effect!r} (want {SYSTEM}, {OFF} "
                         f"or one of {', '.join(names)})")
    try:
        return DockLight(effect, req.get("color", "#FFFFFF"))
    except ValueError as e:
        raise LightError(str(e)) from None


def as_dict(light: DockLight | None) -> dict:
    """The request that gives `light` back: the state file's and the API's form."""
    if light is None:
        return {"effect": SYSTEM}
    if light.effect is None:
        return {"effect": OFF}
    return {"effect": light.effect, "color": light.color}


def from_state(saved: dict, effects: Sequence[DockLightEffect]) -> tuple[DockLight | None, list[str]]:
    """The light the state file holds, the system's when it holds none, and
    why one it holds is left to the system."""
    raw = saved.get("light")
    if raw is None:
        return None, []
    try:
        return parse(raw if isinstance(raw, dict) else {}, effects), []
    except LightError as e:
        return None, [f"light: {e}"]
