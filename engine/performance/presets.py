# SPDX-License-Identifier: MIT
"""
engine.performance.presets — what the app offers as one click.

Every preset is one of the machine's own modes (engine.performance.modes)
with the CPU and GPU power, the CPU's frequency range, and tools for
each of the CPU and GPU (engine.performance.tools), on top of it:

  * the built-in presets are the modes themselves, with all of those left
    to the system but the CPU's power, where config/ gives the mode limits
    of its own (core.yaml's mode cpu_power): then those are written with
    the mode, every time it's put in force. Neither can be changed;
  * the user's own start from one of those modes and set any of the CPU
    limits, the GPU's offset and the CPU's frequency range. Each can stay
    the system's.

Each mode is a category: its built-in preset, which can't be changed, and
the user's made from it. One preset per category is active, the built-in
until another is chosen. Active isn't applied: it is the one the category
stands for, what the button puts in force when it reaches that mode, and
the button walks the categories in the machine's order.

Each preset has settings for each cooling the machine can be in: air, its
own, and a dock's while one is connected (engine.dock.events). They're the
same preset, in the same category, active or not as one; which settings
are in force follows the cooling. A built-in's are the same in every
cooling. The user's are stored under "cooling", by cooling id; one with
none for a cooling uses its air settings.
A cooling's settings are the SETTINGS keys, each left out while it's the
system's.

A preset can also be named for mains and for battery (engine.battery
.events): when the machine changes to that power source, the preset is put
in force. Neither named, a change of power source changes no preset.

Each cooling's settings also name what cools: a fan profile of that
cooling (engine.fans.profiles), and in a dock's cooling a dock profile
(engine.dock.profiles); each None for the system's. Putting the preset in
force puts those in force, so the Fans and Cooling Dock pages only make
and change profiles. A built-in leaves both to the system.

The user's presets live in the profile under "presets", the one last
applied under "preset", and each category's active one under
"preset_active", by mode, and those for mains and battery under
"preset_on_power", by power source (mains, USB-C, battery). Which preset is in force is worked out from the
mode the hardware reports and the settings the profile holds (the CPU's
limits can't be read back), never from the remembered name alone: a mode
changed with the button, or a slider moved, is a preset no longer.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from engine.battery.events import AC, BATTERY, USBC
from engine.dock import profiles as dockprofiles
from engine.dock.events import AIR
from engine.fans import profiles as fanprofiles
from engine.performance import modes, tools
from engine.performance.models import Preset

CUSTOM = "custom"
KEY = "presets"                 # profile: the user's presets
LAST_KEY = "preset"             # profile: the one last applied
ACTIVE_KEY = "preset_active"    # profile: {mode: the preset active in it}
ON_POWER_KEY = "preset_on_power"  # profile: {"ac"/"usbc"/"battery": the preset to apply}
POWER_SEEN_KEY = "power_source_seen"  # profile: the source last seen, to tell a change at start
SOURCES = (AC, USBC, BATTERY)
NAME_MAX = 40
USER_PREFIX = "user-"
# A cooling's settings, as stored and as the profile holds them in force,
# each with the switch that hands it to the system.
SETTINGS = {"cpu_power_w": "cpu_power_system", "cpu_temp_offset_c": "cpu_temp_limit_system",
            "gpu_ctgp_offset": "gpu_power_system",
            "cpu_freq_mhz": "cpu_freq_system", **tools.TOOLS}
# What cools, in a cooling's settings: profile names, None for the system's.
FAN, DOCK = "fan_profile", "dock_profile"
CHOICES = (FAN, DOCK)


class PresetError(ValueError):
    """A preset that can't be saved. Says what, for the person saving it."""


# -- what the machine takes -------------------------------------------------

def _cpu_spec(m):
    if m is None or not m.supports("cpu_power"):
        return None
    return m.cpu_power()


def _temp_spec(m):
    if m is None or not m.supports("cpu_temp_limit"):
        return None
    return m.cpu_temp_limit()


def _gpu_spec(m):
    if m is None or not m.supports("gpu_power"):
        return None
    return m.gpu_power()


def _freq_spec(m):
    if m is None or not m.supports("cpu_freq"):
        return None
    return m.cpu_freq()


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
        if w % lim.step_w:
            raise PresetError(f"CPU {lim.label}: {w} W isn't a multiple of {lim.step_w} W")
        out[lid] = w
    return out


def check_temp(m, raw) -> int | None:
    """`raw` as a temperature offset the CPU takes, or None for the system's."""
    if raw is None:
        return None
    spec = _temp_spec(m)
    if spec is None:
        raise PresetError("this machine doesn't set the CPU's temperature limit")
    try:
        c = int(raw)
    except (TypeError, ValueError):
        raise PresetError(f"{spec.label}: not a number of °C") from None
    if not spec.min_c <= c <= spec.max_c:
        raise PresetError(f"{spec.label}: {c} °C is outside {spec.min_c}-{spec.max_c} °C")
    return c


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


def check_freq(m, raw) -> dict[str, int] | None:
    """`raw` as {"min": MHz, "max": MHz} the CPU takes, or None for the
    system's. PresetError otherwise."""
    if raw is None:
        return None
    spec = _freq_spec(m)
    if spec is None:
        raise PresetError("this machine doesn't set the CPU's frequencies")
    if not isinstance(raw, dict) or set(raw) != {"min", "max"}:
        raise PresetError('CPU frequencies: expected {"min": MHz, "max": MHz}')
    try:
        lo, hi = int(raw["min"]), int(raw["max"])
    except (TypeError, ValueError):
        raise PresetError("CPU frequencies: not a number of MHz") from None
    if not spec.min_mhz <= lo <= hi <= spec.max_mhz:
        raise PresetError(f"CPU frequencies: {lo}-{hi} MHz isn't a range within "
                          f"{spec.min_mhz}-{spec.max_mhz} MHz")
    return {"min": lo, "max": hi}


# What checks each of SETTINGS.
def _tool_check(key: str):
    """What checks the tools `key` (tools.check), for any machine."""
    def check_tool(m, raw) -> list[dict[str, str]] | None:
        try:
            return tools.check(key, raw)
        except tools.ToolError as e:
            raise PresetError(str(e)) from None
    return check_tool


_CHECKS = {"cpu_power_w": check_cpu, "cpu_temp_offset_c": check_temp,
           "gpu_ctgp_offset": check_gpu,
           "cpu_freq_mhz": check_freq,
           **{k: _tool_check(k) for k in tools.TOOLS}}


def check_choice(raw, what: str) -> str | None:
    """`raw` as a profile's name, or None for the system's. Whether there
    is such a profile is the caller's to check: it knows the lists."""
    if raw is None:
        return None
    if not isinstance(raw, str) or not raw.strip() or len(raw) > NAME_MAX:
        raise PresetError(f"{what}: expected a profile's name, or null for the system's")
    return raw


def choices(raw: Mapping, cooling: str) -> dict:
    """The fan and dock profiles a cooling's settings name, checked. Air
    has no dock to name one for."""
    return {FAN: check_choice(raw.get(FAN), "fan profile"),
            DOCK: None if cooling == AIR.id else check_choice(raw.get(DOCK), "dock profile")}


def _checked(m, raw: Mapping) -> dict:
    """Each of SETTINGS in `raw`, checked; None where it's the system's."""
    return {k: check(m, raw.get(k)) for k, check in _CHECKS.items()}


# -- the presets ------------------------------------------------------------

def builtin(m, cooling: str = AIR.id) -> list[Preset]:
    """One per mode of the machine's own, in its order. The same in every
    cooling: the mode, the CPU limits config/ gives it, and the rest the
    system's."""
    return [Preset(d["id"], d["label"], d["desc"], d["id"], builtin=True,
                   cpu_power_w=_builtin_cpu(m, d["cpu_power_w"]),
                   icon=d["icon"], cooling=cooling)
            for d in modes.describe(m)]


def _builtin_cpu(m, raw) -> dict[str, int] | None:
    """A mode's own CPU limits, if the machine takes them (the loader has
    checked them against config/; a machine without cpu_power leaves them)."""
    try:
        return check_cpu(m, raw)
    except PresetError:
        return None


def _blocks(raw: dict) -> dict:
    blocks = raw.get("cooling")
    return blocks if isinstance(blocks, dict) else {}


def _block(raw: dict, cooling: str) -> Mapping:
    """A saved preset's settings in `cooling`: its own, else its air ones,
    else none (all the system's)."""
    blocks = _blocks(raw)
    for c in (cooling, AIR.id):
        if isinstance(blocks.get(c), dict):
            return blocks[c]
    return {}


def _from_profile(m, raw, cooling: str = AIR.id) -> Preset | None:
    """A saved preset in `cooling`, or None if it no longer fits this
    machine (a mode it doesn't have, limits it doesn't take, in any of its
    coolings): left in the profile, not offered."""
    if not isinstance(raw, dict) or not str(raw.get("id", "")).startswith(USER_PREFIX):
        return None
    if raw.get("base") not in _mode_names(m):
        return None
    try:
        for b in [raw, *(v for v in _blocks(raw).values() if isinstance(v, dict))]:
            _checked(m, b)
    except PresetError:
        return None
    block = _block(raw, cooling)
    try:
        chosen = choices(block, cooling)
    except PresetError:
        chosen = {}                       # a name that isn't one: the system's
    return Preset(raw["id"], str(raw.get("label") or raw["id"]), "", raw["base"],
                  **_checked(m, block), **chosen,
                  icon=_mode_icons(m).get(raw["base"], ""), cooling=cooling)


def _mode_icons(m) -> dict[str, str]:
    return {d["id"]: d["icon"] for d in modes.describe(m)}


def user(m, profile: dict, cooling: str = AIR.id) -> list[Preset]:
    out = []
    for raw in profile.get(KEY) or []:
        p = _from_profile(m, raw, cooling)
        if p is not None:
            out.append(p)
    return out


def available(m, profile: dict, cooling: str = AIR.id) -> list[Preset]:
    """By category in the machine's order, each its built-in and then the
    user's in the order they were made; each with its settings in `cooling`."""
    mine = user(m, profile, cooling)
    return [p for b in builtin(m, cooling)
            for p in [b] + [u for u in mine if u.base == b.id]]


def active_in(m, profile: dict, mode: str, cooling: str = AIR.id) -> Preset | None:
    """The preset active in a mode's category: the one chosen, if it is
    still there, else the built-in. None for a mode the machine lacks.
    Active is the preset's, whatever the cooling; `cooling` is which of
    its settings come back."""
    chosen = (profile.get(ACTIVE_KEY) or {}).get(mode) \
        if isinstance(profile.get(ACTIVE_KEY), dict) else None
    own = [p for p in available(m, profile, cooling) if p.base == mode]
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


def find(m, profile: dict, pid: str, cooling: str = AIR.id) -> Preset | None:
    return next((p for p in available(m, profile, cooling) if p.id == pid), None)


def settings_for(m, p: Preset) -> dict:
    """The profile keys that put `p` in force. A group the machine lacks
    isn't mentioned; one the preset leaves to the system is switched to it."""
    out: dict = {"native_mode": p.base}
    specs = {"cpu_power_w": _cpu_spec(m), "cpu_temp_offset_c": _temp_spec(m),
             "gpu_ctgp_offset": _gpu_spec(m),
             "cpu_freq_mhz": _freq_spec(m), **{k: True for k in tools.TOOLS}}
    for key, switch in SETTINGS.items():
        if specs[key] is None:
            continue
        v = getattr(p, key)
        out[switch] = v is None
        if v is not None:
            out[key] = dict(v) if isinstance(v, Mapping) else v
    return out


def current(m, profile: dict, state: dict, cooling: str = AIR.id) -> Preset:
    """What's in force, as a preset: the mode the hardware reports (the
    profile's if it can't), the settings the profile holds that aren't
    the system's, and the fan and dock profiles last put in force. One the
    machine doesn't take counts as the system's."""
    held = {}
    for key, switch in SETTINGS.items():
        held[key] = None
        if profile.get(switch) is False:
            try:
                held[key] = _CHECKS[key](m, profile.get(key))
            except PresetError:
                pass
    base = state.get("native_mode") or profile.get("native_mode")
    fan = profile.get(fanprofiles.LAST_KEY) if profile.get("fan_curve_system") is False else None
    dock = None if cooling == AIR.id else profile.get(dockprofiles.LAST_KEY)
    return Preset(CUSTOM, "Custom", "", base, **held, fan_profile=fan,
                  dock_profile=dock, cooling=cooling)


def _same(a: Preset, b: Preset) -> bool:
    return a.base == b.base and all(getattr(a, k) == getattr(b, k)
                                    for k in (*SETTINGS, *CHOICES))


def match(m, profile: dict, state: dict, cooling: str = AIR.id) -> str:
    """The preset in force, by its settings in `cooling`, or CUSTOM. Two
    presets alike: the one last applied, else the category's active one,
    else the first."""
    now = current(m, profile, state, cooling)
    if now.base is None:
        return CUSTOM
    alike = [p.id for p in available(m, profile, cooling) if _same(p, now)]
    if not alike:
        return CUSTOM
    last = profile.get(LAST_KEY)
    if last in alike:
        return last
    act = active_in(m, profile, now.base, cooling)
    return act.id if act is not None and act.id in alike else alike[0]


def to_follow(m, profile: dict, state: dict, was: str | None, now: str,
              coolings: list[str]) -> str | None:
    """What to put in force on going from cooling `was` to `now`: the
    preset that was running, by its settings in `was`, else the one active
    in the mode in force. `was` None (at start, when nothing is known of
    the cooling before): only a preset running by its settings in another
    cooling, and only if they aren't also right in `now`; Custom is left
    alone. None for nothing to do."""
    if was is None:
        if match(m, profile, state, now) != CUSTOM:
            return None
        for c in coolings:
            if c != now and (pid := match(m, profile, state, c)) != CUSTOM:
                return pid
        return None
    pid = match(m, profile, state, was)
    if pid == CUSTOM:
        pid = match(m, profile, state, now)
    if pid != CUSTOM:
        return pid
    mode = current(m, profile, state).base
    act = active_in(m, profile, mode, now) if mode else None
    return act.id if act is not None else None


def next_in_cycle(m, profile: dict, mode: str | None,
                  source: str | None = None) -> str | None:
    """What the button puts in force after `mode`: the active preset of
    the next category, in the machine's order, skipping the modes the
    firmware won't take on power `source`. Anything else starts over.
    None without presets."""
    cycle = [c for c in modes.ids(m) if c == mode or modes.refusal(m, c, source) is None]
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
    if (temp := _temp_spec(m)) is not None:
        parts.append(f"{temp.label}: system" if p.cpu_temp_offset_c is None
                     else f"{temp.label} {p.cpu_temp_offset_c} °C")
    if _freq_spec(m) is not None:
        f = p.cpu_freq_mhz
        parts.append("CPU clock: system" if f is None else
                     f"CPU clock {f['min'] / 1000:.1f}-{f['max'] / 1000:.1f} GHz")
    if _gpu_spec(m) is not None:
        parts.append("GPU: system" if p.gpu_ctgp_offset is None
                     else f"GPU +{p.gpu_ctgp_offset} W")
    parts.extend(f"{tools.part(k).upper()}: {', '.join(t['name'] for t in getattr(p, k))}"
                 for k in tools.TOOLS if getattr(p, k) is not None)
    if m is not None and m.supports("fan_curve"):
        parts.append(f"fans: {p.fan_profile or 'system'}")
    if p.cooling != AIR.id:
        parts.append(f"dock: {p.dock_profile or 'system'}")
    return ", ".join(parts)


def describe(m, profile: dict, cooling: str = AIR.id,
             coolings: list[str] | None = None) -> list[dict]:
    """The list for the UI, by category. `active`: the one active in its
    category. The settings at the top are those in `cooling`; `cooling`
    has them in each of `coolings`."""
    names = _mode_names(m)
    act = {mid: (a.id if (a := active_in(m, profile, mid)) else None)
           for mid in names}
    coolings = coolings or [cooling]
    by = {c: {p.id: p for p in available(m, profile, c)} for c in coolings}
    return [{"id": p.id, "name": p.name, "label": p.label, "icon": p.icon,
             "desc": summary(m, p), "active": act.get(p.base) == p.id,
             "builtin": p.builtin, "base": p.base, "base_name": names.get(p.base),
             **{k: getattr(p, k) for k in (*SETTINGS, *CHOICES)},
             "cooling": {c: {**{k: getattr(q, k) for k in (*SETTINGS, *CHOICES)},
                             "desc": summary(m, q)}
                         for c in coolings if (q := by[c].get(p.id)) is not None}}
            for p in available(m, profile, cooling)]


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


def _check_block(m, raw, cooling: str) -> dict:
    """One cooling's settings, as stored: only what isn't the system's."""
    if not isinstance(raw, Mapping):
        raise PresetError(f"expected {{{', '.join((*SETTINGS, *CHOICES))}}} for a cooling")
    got = {**_checked(m, raw), **choices(raw, cooling)}
    return {k: v for k, v in got.items() if v is not None}


def _kept_blocks(m, was: dict | None, given: dict, coolings: list[str]) -> dict:
    """The coolings a save doesn't give: what preset `was` had in each, the
    flat settings of old included; for a new one, the settings given for
    air (else the first), with what cools left to the system."""
    if was is not None:
        return {c: _check_block(m, _block(was, c), c)
                for c in dict.fromkeys([*coolings, *_blocks(was)])}
    first = given.get(AIR.id) or next(iter(given.values()))
    return {c: {k: v for k, v in first.items() if k in SETTINGS} for c in coolings}


def save(m, profile: dict, name, base, cpu_power_w=None, gpu_ctgp_offset=None,
         pid: str | None = None, *, cpu_temp_offset_c=None, cpu_freq_mhz=None, fan_profile=None,
         dock_profile=None, cpu_tools=None, gpu_tools=None,
         cooling: str | None = None,
         coolings: list[str] | None = None,
         variants: Mapping[str, Mapping] | None = None) -> tuple[dict, Preset]:
    """Add a preset to `profile` (a copy is returned), or replace the
    user's preset `pid`. PresetError if it can't be.

    Which coolings the settings are for: `variants`, {cooling: {the
    SETTINGS and CHOICES keys}}, each its own; else those given here for
    `cooling`; else for all of `coolings`. A cooling of `coolings` not
    given keeps what it had, or, for a new preset, takes the air settings
    given (else the first), and leaves what cools to the system: profiles
    are a cooling's own."""
    name = _name(name)
    coolings = list(coolings or [AIR.id])
    if base not in _mode_names(m):
        raise PresetError(f"{base!r} isn't one of this machine's modes")
    if variants is None:
        block = {"cpu_power_w": cpu_power_w, "cpu_temp_offset_c": cpu_temp_offset_c,
                 "gpu_ctgp_offset": gpu_ctgp_offset,
                 "cpu_freq_mhz": cpu_freq_mhz, FAN: fan_profile, DOCK: dock_profile,
                 "cpu_tools": cpu_tools, "gpu_tools": gpu_tools}
        variants = {c: block for c in ([cooling] if cooling else coolings)}
    if not variants:
        raise PresetError("no settings to save")
    given = {str(c): _check_block(m, v, str(c)) for c, v in variants.items()}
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
    blocks = {**_kept_blocks(m, was, given, coolings), **given}
    entry = {"id": pid, "label": name, "base": base, "cooling": blocks}
    if any(r.get("id") == pid for r in saved):
        saved = [entry if r.get("id") == pid else r for r in saved]
    else:
        saved.append(entry)
    out = {**profile, KEY: saved}
    return out, find(m, out, pid, cooling or AIR.id)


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
    return _drop_on_power(out, pid)


def on_power(profile: dict) -> dict:
    """{source: the preset put in force on changing to it, or None}."""
    raw = profile.get(ON_POWER_KEY)
    raw = raw if isinstance(raw, dict) else {}
    return {s: raw.get(s) if isinstance(raw.get(s), str) else None for s in SOURCES}


def set_on_power(m, profile: dict, source, pid) -> dict:
    """Name the preset for changing to `source` (one of SOURCES); None
    for none. Any preset the firmware takes the mode of on that source,
    the built-ins included."""
    if source not in SOURCES:
        raise PresetError(f"power source: expected one of {list(SOURCES)}")
    p = find(m, profile, pid) if isinstance(pid, str) else None
    if pid is not None and p is None:
        raise PresetError(f"unknown preset {pid!r}")
    if p is not None and (why := modes.refusal(m, p.base, source)):
        raise PresetError(why)
    chosen = {s: v for s, v in on_power(profile).items() if v is not None}
    if pid is None:
        chosen.pop(source, None)
    else:
        chosen[source] = pid
    out = {**profile, ON_POWER_KEY: chosen}
    if not chosen:
        out.pop(ON_POWER_KEY)
    return out


def for_power(m, profile: dict, source) -> str | None:
    """The preset to put in force on changing to `source`, if one is named
    and still there."""
    pid = on_power(profile).get(source)
    return pid if pid is not None and find(m, profile, pid) is not None else None


def _drop_on_power(profile: dict, pid: str) -> dict:
    """A deleted preset is no longer what a power source puts in force."""
    if pid not in on_power(profile).values():
        return profile
    chosen = {s: v for s, v in on_power(profile).items() if v not in (None, pid)}
    out = {**profile, ON_POWER_KEY: chosen}
    if not chosen:
        out.pop(ON_POWER_KEY)
    return out
