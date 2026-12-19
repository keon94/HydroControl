# SPDX-License-Identifier: MIT
"""
engine.dock.profiles — the cooling dock's fan and pump, together, by name.

A dock profile is a fan curve and a pump curve (engine.dock.curves), each a
curve or the system's, under one name. SYSTEM, the dock's own, leaves both
to the system and can't change. Which profile is in force isn't chosen
here: a preset names one for each dock cooling (engine.performance
.presets), and putting the preset in force sends it to the dock.

The user's live in the profile under "dock_profiles":
{name: {"fan": curve or None, "pump": curve or None}}, each curve as
curves.as_dict holds it. Each is checked against the dock's limits when
saved and again when read: one that doesn't fit isn't offered. The one
last sent to the dock is "dock_profile" (absent: the system's).
"""

from __future__ import annotations

from engine.dock import curves
from engine.dock.curves import CurveError
from engine.dock.models import DockCurves

KEY = "dock_profiles"          # profile: {name: {"fan": ..., "pump": ...}}
LAST_KEY = "dock_profile"      # profile: the one last sent to the dock
SYSTEM = "System"
NAME_MAX = 40


def _checked(adapter, raw, label: str) -> DockCurves:
    """`raw`, {"fan": curve or None, "pump": curve or None}, checked
    against the dock's limits."""
    if not isinstance(raw, dict):
        raise CurveError(f"{label}: expected {{fan, pump}}")
    fan, pump = raw.get("fan"), raw.get("pump")
    try:
        return DockCurves(
            None if fan is None else curves.check_fan(fan, adapter.fan_range),
            None if pump is None else curves.check_pump(pump, adapter.pump_modes,
                                                        adapter.pump_off))
    except CurveError as e:
        raise CurveError(f"{label}: {e}") from None


def _saved(profile: dict) -> dict:
    mine = profile.get(KEY)
    return dict(mine) if isinstance(mine, dict) else {}


def _mine(adapter, profile: dict) -> dict[str, DockCurves]:
    out = {}
    for name, raw in _saved(profile).items():
        try:
            out[name] = _checked(adapter, raw, name)
        except CurveError:
            continue
    return out


def _entry(name: str, c: DockCurves, builtin: bool) -> dict:
    return {"name": name, "builtin": builtin,
            "fan": curves.as_dict(c.fan), "pump": curves.as_dict(c.pump)}


def profiles(adapter, profile: dict) -> list[dict]:
    """[{name, builtin, fan, pump}]: SYSTEM first, then the user's."""
    return [_entry(SYSTEM, DockCurves(), True)] + \
        [_entry(n, c, False) for n, c in _mine(adapter, profile).items()]


def curves_of(adapter, profile: dict, name: str | None) -> DockCurves | None:
    """What profile `name` sends the dock, or None if there's none such.
    None or SYSTEM: both the system's."""
    if name is None or name == SYSTEM:
        return DockCurves()
    return _mine(adapter, profile).get(name)


def _name(raw) -> str:
    name = " ".join(str(raw or "").split())
    if not name:
        raise CurveError("a dock profile needs a name")
    if len(name) > NAME_MAX:
        raise CurveError(f"a name is at most {NAME_MAX} characters")
    if name.casefold() == SYSTEM.casefold():
        raise CurveError(f"{SYSTEM!r} is the dock's own; pick another name")
    return name


def save(adapter, profile: dict, name, fan, pump, *,
         new: bool = False) -> tuple[dict, str]:
    """`profile` (a copy) with `fan` and `pump` saved as `name`, and the
    name as saved. `new`: refused if `name` is taken."""
    name = _name(name)
    checked = _checked(adapter, {"fan": fan, "pump": pump}, name)
    saved = _saved(profile)
    taken = next((n for n in saved if n.casefold() == name.casefold()), None)
    if new and taken is not None:
        raise CurveError(f"there's a profile named {name!r} already: pick another name")
    mine = {n: r for n, r in saved.items() if n != taken}
    mine[name] = {"fan": curves.as_dict(checked.fan), "pump": curves.as_dict(checked.pump)}
    return {**profile, KEY: mine}, name


def rename(profile: dict, name: str, to) -> tuple[dict, str]:
    saved = _saved(profile)
    if name not in saved:
        raise CurveError("only your own dock profiles can be renamed")
    to = _name(to)
    if any(n.casefold() == to.casefold() for n in saved if n != name):
        raise CurveError(f"there's a profile named {to!r} already: pick another name")
    out = {**profile, KEY: {to if n == name else n: r for n, r in saved.items()}}
    if out.get(LAST_KEY) == name:
        out[LAST_KEY] = to
    return out, to


def delete(profile: dict, name: str) -> dict:
    saved = _saved(profile)
    if name not in saved:
        raise CurveError("only your own dock profiles can be deleted")
    del saved[name]
    out = {**profile, KEY: saved}
    if out.get(LAST_KEY) == name:
        del out[LAST_KEY]
    return out
