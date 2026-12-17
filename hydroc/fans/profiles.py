# SPDX-License-Identifier: MIT
"""
hydroc.fans.profiles — named fan curves, a list of them per cooling.

A fan profile is a curve for every fan, under a name, for one cooling the
machine can be in: air, or a dock's while one is connected
(hydroc.lpp.events). Each cooling has its own profiles, apart from the
others': a profile for water is made, changed and named on its own. The
machine's own (FanCurves.presets) are offered in every cooling.

Which profile is in force isn't chosen here: a preset names one for each
of its coolings (hydroc.performance.presets), and putting the preset in
force puts it in force. The fans left to the system are no profile.

The user's live in the profile under "fan_profiles_by_cooling":
{cooling id: {name: {fan: [[up, down, duty], ...]}}}. Every one is checked
against the machine's limits when saved and again when read: one that
doesn't fit isn't offered. Those saved before each cooling had its own
("fan_profiles": {name: {"cooling": {cooling id: curves}}}) are split by
upgrade(), one in each cooling, under the same name.

Which profile is in force is worked out from the curves in force, never
from a remembered name alone: a point dragged is a profile no longer. The
one last put in force ("fan_profile") settles which, when two have the
same curves.
"""

from __future__ import annotations

from hydroc.fans.curves import CurveError, as_lists, check
from vendors.models import FanCurves

KEY = "fan_profiles_by_cooling"   # profile: {cooling id: {name: curves}}
LAST_KEY = "fan_profile"          # profile: the one last put in force
LEGACY_KEY = "fan_profiles"       # profile: one set across coolings, before
LEGACY_FOR_KEY = "fan_profile_for"  # profile: {cooling id: name}, before presets chose
NAME_MAX = 40

Curves = dict[str, list[list[int]]]          # {fan: [[up, down, duty], ...]}


def _curves(raw, spec: FanCurves, label: str) -> Curves:
    """`raw` as checked curves, one for each of the machine's fans."""
    if not isinstance(raw, dict):
        raise CurveError(f"{label}: expected a curve for each of {list(spec.fans)}")
    missing = [f for f in spec.fans if f not in raw]
    if missing:
        raise CurveError(f"{label}: no curve for {', '.join(missing)}")
    return {f: as_lists(check(raw[f], spec, f"{label} {f}")) for f in spec.fans}


def _saved(profile: dict, cooling: str) -> dict:
    """The user's raw profiles for `cooling`, by name."""
    by = profile.get(KEY)
    mine = by.get(cooling) if isinstance(by, dict) else None
    return dict(mine) if isinstance(mine, dict) else {}


def _mine(spec: FanCurves, profile: dict, cooling: str) -> dict[str, Curves]:
    """The user's for `cooling` that fit this machine, checked."""
    out = {}
    for name, raw in _saved(profile, cooling).items():
        try:
            out[name] = _curves(raw, spec, name)
        except CurveError:
            continue
    return out


def profiles(spec: FanCurves, profile: dict, cooling: str) -> list[dict]:
    """[{name, builtin, curves}] for `cooling`: the machine's first, then
    the user's."""
    out = [{"name": name, "builtin": True,
            "curves": {f: as_lists(pts) for f, pts in curves.items()}}
           for name, curves in spec.presets.items()]
    out += [{"name": name, "builtin": False, "curves": curves}
            for name, curves in _mine(spec, profile, cooling).items()]
    return out


def curves_of(spec: FanCurves, profile: dict, name: str, cooling: str) -> Curves | None:
    """The curves of profile `name` in `cooling`, or None."""
    return next((p["curves"] for p in profiles(spec, profile, cooling)
                 if p["name"] == name), None)


def active(spec: FanCurves, profile: dict, in_force: dict, cooling: str) -> str | None:
    """The profile of `cooling` whose curves are `in_force` ({fan: points}),
    or None. Two alike: the one last put in force, else the first."""
    want = {f: [list(p) for p in in_force.get(f) or []] for f in spec.fans}
    alike = [p["name"] for p in profiles(spec, profile, cooling) if p["curves"] == want]
    if not alike:
        return None
    last = profile.get(LAST_KEY)
    return last if last in alike else alike[0]


def _name(raw, spec: FanCurves) -> str:
    name = " ".join(str(raw or "").split())
    if not name:
        raise CurveError("a fan profile needs a name")
    if len(name) > NAME_MAX:
        raise CurveError(f"a name is at most {NAME_MAX} characters")
    if any(n.casefold() == name.casefold() for n in spec.presets):
        raise CurveError(f"{name!r} is one of the machine's own; pick another name")
    return name


def _with(profile: dict, cooling: str, mine: dict) -> dict:
    """`profile` (a copy) with `mine` the user's profiles for `cooling`."""
    by = profile.get(KEY)
    by = dict(by) if isinstance(by, dict) else {}
    by[cooling] = mine
    return {**profile, KEY: by}


def save(spec: FanCurves, profile: dict, name, curves, *, cooling: str,
         new: bool = False) -> tuple[dict, str]:
    """`profile` (a copy) with `curves` saved as `name` in `cooling`, and
    the name as saved. `new`: refused if `name` is taken there."""
    name = _name(name, spec)
    checked = _curves(curves, spec, name)
    saved = _saved(profile, cooling)
    taken = next((n for n in saved if n.casefold() == name.casefold()), None)
    if new and taken is not None:
        raise CurveError(f"there's a profile named {name!r} already: pick another name")
    mine = {n: r for n, r in saved.items() if n != taken}
    mine[name] = checked
    return _with(profile, cooling, mine), name


def rename(spec: FanCurves, profile: dict, name: str, to, *,
           cooling: str) -> tuple[dict, str]:
    """`profile` (a copy) with the user's profile `name` in `cooling` called
    `to`, in its place; and the new name as saved."""
    saved = _saved(profile, cooling)
    if name not in saved:
        raise CurveError("only your own fan profiles can be renamed")
    to = _name(to, spec)
    if any(n.casefold() == to.casefold() for n in saved if n != name):
        raise CurveError(f"there's a profile named {to!r} already: pick another name")
    out = _with(profile, cooling, {to if n == name else n: r for n, r in saved.items()})
    if out.get(LAST_KEY) == name:
        out[LAST_KEY] = to
    return out, to


def delete(profile: dict, name: str, *, cooling: str) -> dict:
    saved = _saved(profile, cooling)
    if name not in saved:
        raise CurveError("only your own fan profiles can be deleted")
    del saved[name]
    return _with(profile, cooling, saved)


def _legacy_in(raw: dict, cooling: str):
    """A profile saved across coolings: its curves in `cooling`, else its
    air ones, else the flat ones saved before there were coolings."""
    blocks = raw.get("cooling") if isinstance(raw.get("cooling"), dict) else {}
    for c in (cooling, "air"):
        if isinstance(blocks.get(c), dict):
            return blocks[c]
    return raw


def upgrade(profile: dict, coolings: list[str]) -> dict:
    """`profile` with the fan profiles saved across coolings split into one
    in each of `coolings`, under the same name: each the curves it had
    there. Unchanged if there are none. Which was chosen for a cooling
    (LEGACY_FOR_KEY) is left for the presets to take up."""
    legacy = profile.get(LEGACY_KEY)
    if not isinstance(legacy, dict):
        return profile
    out = {k: v for k, v in profile.items() if k != LEGACY_KEY}
    for c in coolings:
        mine = _saved(out, c)
        for name, raw in legacy.items():
            if isinstance(raw, dict) and name not in mine:
                mine[name] = _legacy_in(raw, c)
        out = _with(out, c, mine)
    return out
