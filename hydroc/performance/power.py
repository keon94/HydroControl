# SPDX-License-Identifier: MIT
"""What the UI is told about the settings that sit on top of a mode: CPU
and GPU power, the CPU's frequency range, and the fan curves. Each is the system's until the user takes
it (hydroc.core.hardware.GROUPS); the shapes and limits are the machine's.
"""

from __future__ import annotations

from dataclasses import asdict

from hydroc.core.hardware import GROUP, GROUPS, is_system
from hydroc.lpp.events import AIR
from hydroc.performance import fanprofiles, fans
from vendors.protocols import MachineError, MachineProtocol, Unsupported

_ERRORS = (MachineError, Unsupported, RuntimeError, OSError)


def carried(profile: dict) -> dict:
    """The user's groups from `profile`, to go with a mode
    change: the firmware resets what the mode sets, and these are written
    again after it. Nothing of a group that's the system's."""
    out = {}
    for g in GROUPS:
        if not is_system(g, profile):
            out[g.switch] = False
            out.update({k: profile[k] for k in g.keys if k in profile})
    return out


def _spec(m: MachineProtocol | None, cap: str, read):
    if m is None or not m.supports(cap):
        return None, (m.unavailable(cap) if m is not None else "machine not identified")
    try:
        return read(), None
    except _ERRORS as e:
        return None, str(e)


def fan_spec(m: MachineProtocol | None):
    """(the machine's fan curve limits, None), or (None, why it has none)."""
    return _spec(m, "fan_curve", lambda: m.fan_curves())


def fan_intent(spec, profile: dict) -> dict | None:
    """The curves `profile` holds in force, {fan: points}, or None while
    the fans are the system's. The intent, not a read: reading the curves
    back takes the machine seconds."""
    if is_system(GROUP["fan_curve"], profile):
        return None
    return {f: profile.get(f"fan_curve_{f}") or [] for f in spec.fans}


def status(m: MachineProtocol | None, profile: dict) -> dict:
    """GET /api/power: each group's limits, the profile's switch, and why a
    machine lacks one."""
    out = {}
    for g, read in ((GROUP["cpu_power"], lambda: m.cpu_power()),
                    (GROUP["gpu_power"], lambda: m.gpu_power()),
                    (GROUP["cpu_freq"], lambda: m.cpu_freq())):
        spec, why = _spec(m, g.capability, read)
        out[g.capability] = {"supported": spec is not None, "why": why,
                             "system": is_system(g, profile),
                             "spec": asdict(spec) if spec is not None else None}
    return out


def fan_status(m: MachineProtocol | None, profile: dict, state: dict, *,
               busy: str | None = None, cooling: str = AIR.id,
               coolings: list[str] | None = None) -> dict:
    """GET /api/fan: the curves' limits and presets, whether they're the
    system's, the curves in force (else the saved ones, to edit), the named
    profiles (the machine's and the user's, each with its curves in every
    one of `coolings`) and which of them is in force, by its curves in
    `cooling`, the cooling in force.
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
               presets={name: {f: fans.as_lists(pts) for f, pts in curves.items()}
                        for name, curves in spec.presets.items()})
    for f in spec.fans:
        key = f"fan_curve_{f}"
        out[f] = state.get(key) or profile.get(key)
    out["profiles"] = fanprofiles.profiles(spec, profile, cooling, coolings)
    out["active_profile"] = (None if out["system"] or busy else
                             fanprofiles.active(spec, profile, {f: out[f] for f in spec.fans},
                                                cooling))
    return out

