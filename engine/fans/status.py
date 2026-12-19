# SPDX-License-Identifier: MIT
"""What the UI is told about the machine's fan curves: their limits, the
machine's own curves, whether they're the system's, the curves in force,
and the named profiles with the one in force among them.
"""

from __future__ import annotations

from engine.core.hardware import GROUP, is_system
from engine.core.machine import read_capability
from engine.dock.events import AIR
from engine.fans import profiles
from engine.fans.curves import as_lists
from vendors.models import FanCurves
from vendors.protocols import MachineProtocol


def fan_spec(m: MachineProtocol | None) -> tuple[FanCurves | None, str | None]:
    """(the machine's fan curve limits, None), or (None, why it has none)."""
    return read_capability(m, "fan_curve", lambda: m.fan_curves())


def fan_intent(spec: FanCurves, profile: dict) -> dict | None:
    """The curves `profile` holds in force, {fan: points}, or None while
    the fans are the system's. The intent, not a read: reading the curves
    back takes the machine seconds."""
    if is_system(GROUP["fan_curve"], profile):
        return None
    return {f: profile.get(f"fan_curve_{f}") or [] for f in spec.fans}


def fan_status(m: MachineProtocol | None, profile: dict, state: dict, *,
               busy: str | None = None, cooling: str = AIR.id,
               coolings: list[str] | None = None) -> dict:
    """GET /api/fan: the curves' limits and presets, whether they're the
    system's, the curves in force (else the saved ones, to edit), the named
    profiles of `cooling`, the cooling in force, and of each of `coolings`
    ("by_cooling"), and which of them is in force, by its curves.
    `busy`: the curves are being read or written (FanState.phase), so
    which profile is in force isn't known yet."""
    g = GROUP["fan_curve"]
    spec, why = fan_spec(m)
    out = {"supported": spec is not None, "why": why, "system": is_system(g, profile),
           "busy": busy,
           "fans": [], "presets": {}, "min_duty": None, "max_temp_c": None,
           "min_points": None, "max_points": None, "note": ""}
    if spec is None:
        return out
    out.update(fans=list(spec.fans), min_duty=spec.min_duty, max_temp_c=spec.max_temp_c,
               min_points=spec.min_points, max_points=spec.max_points, note=spec.note,
               presets={name: {f: as_lists(pts) for f, pts in curves.items()}
                        for name, curves in spec.presets.items()})
    for f in spec.fans:
        key = f"fan_curve_{f}"
        out[f] = state.get(key) or profile.get(key)
    out["profiles"] = profiles.profiles(spec, profile, cooling)
    out["by_cooling"] = {c: profiles.profiles(spec, profile, c)
                         for c in dict.fromkeys([cooling, *(coolings or [])])}
    out["active_profile"] = (None if out["system"] or busy else
                             profiles.active(spec, profile, {f: out[f] for f in spec.fans},
                                             cooling))
    return out
