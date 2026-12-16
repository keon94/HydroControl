# SPDX-License-Identifier: MIT
"""
hydroc.performance.presets — what the app offers as one click.

Every preset is one of the machine's own modes (hydroc.performance.modes)
with the CPU and GPU power on top of it:

  * the built-in presets are the modes themselves, with both left to the
    system: exactly what the machine does on its own, and nothing written
    but the mode;
  * the user's own start from one of those modes and set the CPU limits,
    the GPU's offset, or both. Either can stay the system's.

Each mode is a category: its built-in preset, which can't be changed, and
the user's made from it. One preset per category is active, the built-in
until another is chosen. Active isn't applied: it is the one the category
stands for, what the button puts in force when it reaches that mode, and
the button walks the categories in the machine's order.

The fans and the cooling dock are not part of a preset: they're set on
their own pages, and picking a preset leaves them as they are.

The user's presets live in the profile under "presets", the one last
applied under "preset", and each category's active one under
"preset_active", by mode. Which preset is in force is worked out from the
mode the hardware reports and the CPU and GPU the profile holds (the CPU's
limits can't be read back), never from the remembered name alone: a mode
changed with the button, or a slider moved, is a preset no longer.
"""

from __future__ import annotations

import re

from hydroc.performance import modes
from hydroc.performance.models import Preset

CUSTOM = "custom"
KEY = "presets"                 # profile: the user's presets
LAST_KEY = "preset"             # profile: the one last applied
ACTIVE_KEY = "preset_active"    # profile: {mode: the preset active in it}
NAME_MAX = 40
USER_PREFIX = "user-"


class PresetError(ValueError):
    """A preset that can't be saved. Says what, for the person saving it."""


# -- what the machine takes -------------------------------------------------

def _cpu_spec(m):
    if m is None or not m.supports("cpu_power"):
        return None
    return m.cpu_power()


def _gpu_spec(m):
    if m is None or not m.supports("gpu_power"):
        return None
    return m.gpu_power()


def _mode_names(m) -> dict[str, str]:
    return {d["id"]: d["name"] for d in modes.describe(m)}


def check_cpu(m, raw) -> dict[str, int] | None:
    """`raw` as {limit id: watts} the machine takes, or None for the
    system's. PresetError otherwise."""
    if raw is None:
        return None
    spec = _cpu_spec(m)
    if spec is None:
        raise PresetError("this machine doesn't set CPU power")
    if not isinstance(raw, dict):
        raise PresetError("CPU power: expected {limit: watts}")
    want = {lim.id: lim for lim in spec.limits}
    if set(raw) != set(want):
        raise PresetError(f"CPU power: expected the limits {sorted(want)}")
    out = {}
    for lid, lim in want.items():
        try:
            w = int(raw[lid])
        except (TypeError, ValueError):
            raise PresetError(f"CPU {lim.label}: not a number of watts") from None
        if not lim.min_w <= w <= lim.max_w:
            raise PresetError(f"CPU {lim.label}: {w} W is outside "
                              f"{lim.min_w}-{lim.max_w} W")
        out[lid] = w
    return out


def check_gpu(m, raw) -> int | None:
    """`raw` as a GPU offset the machine takes, or None for the system's."""
    if raw is None:
        return None
    spec = _gpu_spec(m)
    if spec is None:
        raise PresetError("this machine doesn't set GPU power")
    try:
        w = int(raw)
    except (TypeError, ValueError):
        raise PresetError("GPU power: not a number of watts") from None
    if not spec.min_w <= w <= spec.max_w:
        raise PresetError(f"GPU power: +{w} W is outside +{spec.min_w}-+{spec.max_w} W")
    return w


# -- the presets ------------------------------------------------------------

def builtin(m) -> list[Preset]:
    """One per mode of the machine's own, in its order."""
    return [Preset(d["id"], d["label"], d["desc"], d["id"], builtin=True,
                   icon=d["icon"])
            for d in modes.describe(m)]


def _from_profile(m, raw) -> Preset | None:
    """A saved preset, or None if it no longer fits this machine (a mode
    it doesn't have, limits it doesn't take): left in the profile, not
    offered."""
    if not isinstance(raw, dict) or not str(raw.get("id", "")).startswith(USER_PREFIX):
        return None
    if raw.get("base") not in _mode_names(m):
        return None
    try:
        cpu = check_cpu(m, raw.get("cpu_power_w"))
        gpu = check_gpu(m, raw.get("gpu_ctgp_offset"))
    except PresetError:
        return None
    return Preset(raw["id"], str(raw.get("label") or raw["id"]), "",
                  raw["base"], cpu, gpu, icon=_mode_icons(m).get(raw["base"], ""))


def _mode_icons(m) -> dict[str, str]:
    return {d["id"]: d["icon"] for d in modes.describe(m)}


def user(m, profile: dict) -> list[Preset]:
    out = []
    for raw in profile.get(KEY) or []:
        p = _from_profile(m, raw)
        if p is not None:
            out.append(p)
    return out


def available(m, profile: dict) -> list[Preset]:
    """By category in the machine's order, each its built-in and then the
    user's in the order they were made."""
    mine = user(m, profile)
    return [p for b in builtin(m) for p in [b] + [u for u in mine if u.base == b.id]]


def active_in(m, profile: dict, mode: str) -> Preset | None:
    """The preset active in a mode's category: the one chosen, if it is
    still there, else the built-in. None for a mode the machine lacks."""
    chosen = (profile.get(ACTIVE_KEY) or {}).get(mode) \
        if isinstance(profile.get(ACTIVE_KEY), dict) else None
    own = [p for p in available(m, profile) if p.base == mode]
    return next((p for p in own if p.id == chosen), None) or \
        next((p for p in own if p.builtin), None)


def activate(profile: dict, p: Preset) -> dict:
    """`profile` (a copy) with `p` the active one in its category."""
    act = profile.get(ACTIVE_KEY)
    act = dict(act) if isinstance(act, dict) else {}
    if p.builtin:
        act.pop(p.base, None)            # the default needs no saying
    else:
        act[p.base] = p.id
    out = {**profile, ACTIVE_KEY: act}
    if not act:
        out.pop(ACTIVE_KEY)
    return out


def find(m, profile: dict, pid: str) -> Preset | None:
    return next((p for p in available(m, profile) if p.id == pid), None)


def settings_for(m, p: Preset) -> dict:
    """The profile keys that put `p` in force. A group the machine lacks
    isn't mentioned; one the preset leaves to the system is switched to it."""
    out: dict = {"native_mode": p.base}
    if _cpu_spec(m) is not None:
        out["cpu_power_system"] = p.cpu_power_w is None
        if p.cpu_power_w is not None:
            out["cpu_power_w"] = dict(p.cpu_power_w)
    if _gpu_spec(m) is not None:
        out["gpu_power_system"] = p.gpu_ctgp_offset is None
        if p.gpu_ctgp_offset is not None:
            out["gpu_ctgp_offset"] = p.gpu_ctgp_offset
    return out


def current(m, profile: dict, state: dict) -> Preset:
    """What's in force, as a preset: the mode the hardware reports (the
    profile's if it can't), and the CPU and GPU the profile holds."""
    cpu = gpu = None
    if _cpu_spec(m) is not None and profile.get("cpu_power_system") is False:
        try:
            cpu = check_cpu(m, profile.get("cpu_power_w"))
        except PresetError:
            cpu = None
    if _gpu_spec(m) is not None and profile.get("gpu_power_system") is False:
        try:
            gpu = check_gpu(m, profile.get("gpu_ctgp_offset"))
        except PresetError:
            gpu = None
    base = state.get("native_mode") or profile.get("native_mode")
    return Preset(CUSTOM, "Custom", "", base, cpu, gpu)


def _same(a: Preset, b: Preset) -> bool:
    return (a.base, a.cpu_power_w, a.gpu_ctgp_offset) == \
        (b.base, b.cpu_power_w, b.gpu_ctgp_offset)


def match(m, profile: dict, state: dict) -> str:
    """The preset in force, or CUSTOM. Two presets alike: the one last
    applied, else the category's active one, else the first."""
    now = current(m, profile, state)
    if now.base is None:
        return CUSTOM
    alike = [p.id for p in available(m, profile) if _same(p, now)]
    if not alike:
        return CUSTOM
    last = profile.get(LAST_KEY)
    if last in alike:
        return last
    act = active_in(m, profile, now.base)
    return act.id if act is not None and act.id in alike else alike[0]


def next_in_cycle(m, profile: dict, mode: str | None) -> str | None:
    """What the button puts in force after `mode`: the active preset of
    the next category, in the machine's order. Anything else starts over.
    None without presets."""
    cycle = modes.ids(m)
    if not cycle:
        return None
    nxt = cycle[0] if mode not in cycle else cycle[(cycle.index(mode) + 1) % len(cycle)]
    p = active_in(m, profile, nxt)
    return p.id if p is not None else None


def summary(m, p: Preset) -> str:
    """One line of what a preset sets, for the list."""
    if p.builtin:
        return p.description
    names = _mode_names(m)
    parts = [f"{names.get(p.base, p.base)} mode"]
    spec = _cpu_spec(m)
    if spec is not None:
        parts.append("CPU: system" if p.cpu_power_w is None else
                     "CPU " + " / ".join(f"{p.cpu_power_w[lim.id]}"
                                         for lim in spec.limits) + " W")
    if _gpu_spec(m) is not None:
        parts.append("GPU: system" if p.gpu_ctgp_offset is None
                     else f"GPU +{p.gpu_ctgp_offset} W")
    return ", ".join(parts)


def describe(m, profile: dict) -> list[dict]:
    """The list for the UI, by category. `active`: the one active in its
    category."""
    names = _mode_names(m)
    act = {mid: (a.id if (a := active_in(m, profile, mid)) else None)
           for mid in names}
    return [{"id": p.id, "name": p.name, "label": p.label, "icon": p.icon,
             "desc": summary(m, p), "active": act.get(p.base) == p.id,
             "builtin": p.builtin, "base": p.base, "base_name": names.get(p.base),
             "cpu_power_w": p.cpu_power_w, "gpu_ctgp_offset": p.gpu_ctgp_offset}
            for p in available(m, profile)]


# -- the user's own: save, rename, delete -----------------------------------

def _name(raw) -> str:
    name = " ".join(str(raw or "").split())
    if not name:
        raise PresetError("a preset needs a name")
    if len(name) > NAME_MAX:
        raise PresetError(f"a name is at most {NAME_MAX} characters")
    return name


def _taken(m, profile: dict, name: str, but: str | None = None) -> bool:
    return any(p.label.casefold() == name.casefold() and p.id != but
               for p in available(m, profile))


def _new_id(profile: dict, name: str) -> str:
    stem = USER_PREFIX + (re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-") or "preset")
    have = {str(r.get("id")) for r in profile.get(KEY) or [] if isinstance(r, dict)}
    pid, n = stem, 2
    while pid in have:
        pid, n = f"{stem}-{n}", n + 1
    return pid


def save(m, profile: dict, name, base, cpu_power_w=None, gpu_ctgp_offset=None,
         pid: str | None = None) -> tuple[dict, Preset]:
    """Add a preset to `profile` (a copy is returned), or replace the
    user's preset `pid`. PresetError if it can't be."""
    name = _name(name)
    if base not in _mode_names(m):
        raise PresetError(f"{base!r} isn't one of this machine's modes")
    cpu = check_cpu(m, cpu_power_w)
    gpu = check_gpu(m, gpu_ctgp_offset)
    saved = [r for r in profile.get(KEY) or [] if isinstance(r, dict)]
    if pid is not None and not any(r.get("id") == pid for r in saved):
        raise PresetError("only your own presets can be changed")
    was = next((r for r in saved if r.get("id") == pid), None)
    if was is not None and was.get("base") != base:
        names = _mode_names(m)
        raise PresetError(f"{was.get('label')!r} is a {names.get(was.get('base'))} "
                          f"preset: it can't take {names.get(base, base)}")
    if _taken(m, profile, name, but=pid):
        raise PresetError(f"there's already a preset called {name!r}")
    pid = pid or _new_id(profile, name)
    entry = {"id": pid, "label": name, "base": base}
    if cpu is not None:
        entry["cpu_power_w"] = cpu
    if gpu is not None:
        entry["gpu_ctgp_offset"] = gpu
    if any(r.get("id") == pid for r in saved):
        saved = [entry if r.get("id") == pid else r for r in saved]
    else:
        saved.append(entry)
    return {**profile, KEY: saved}, Preset(pid, name, "", base, cpu, gpu,
                                           icon=_mode_icons(m).get(base, ""))


def rename(m, profile: dict, pid: str, name) -> dict:
    name = _name(name)
    saved = [r for r in profile.get(KEY) or [] if isinstance(r, dict)]
    if not any(r.get("id") == pid for r in saved):
        raise PresetError("only your own presets can be renamed")
    if _taken(m, profile, name, but=pid):
        raise PresetError(f"there's already a preset called {name!r}")
    return {**profile, KEY: [dict(r, label=name) if r.get("id") == pid else r
                             for r in saved]}


def delete(profile: dict, pid: str) -> dict:
    saved = [r for r in profile.get(KEY) or [] if isinstance(r, dict)]
    if not any(r.get("id") == pid for r in saved):
        raise PresetError("only your own presets can be deleted")
    out = {**profile, KEY: [r for r in saved if r.get("id") != pid]}
    if out.get(LAST_KEY) == pid:
        out.pop(LAST_KEY)
    act = out.get(ACTIVE_KEY)
    if isinstance(act, dict) and pid in act.values():
        # Its category falls back to the built-in.
        out[ACTIVE_KEY] = {k: v for k, v in act.items() if v != pid}
        if not out[ACTIVE_KEY]:
            out.pop(ACTIVE_KEY)
    return out
