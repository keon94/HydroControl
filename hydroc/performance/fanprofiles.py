# SPDX-License-Identifier: MIT
"""
hydroc.performance.fanprofiles — named fan curves, one set per cooling.

A fan profile is a curve for every fan, under a name. The machine's own
come from its class (FanCurves.presets) and are the same in every cooling.
The user's have curves for each cooling the machine can be in: air, and a
dock's while one is connected (hydroc.lpp.events). They're one profile;
which of its curves are in force follows the cooling, as a preset's
settings do (hydroc.performance.presets).

The user's live in the profile under "fan_profiles":
{name: {"cooling": {cooling id: {fan: [[up, down, duty], ...]}}}}. One with
no curves for a cooling uses its air curves; one saved before there were
any ({name: {fan: ...}}) uses those for all. Every set is checked against
the machine's limits when saved and again when read: a profile with one
that doesn't fit isn't offered.

Which profile is in force is worked out from the curves in force, never
from a remembered name alone: a point dragged is a profile no longer. The
one last put in force ("fan_profile") only settles which, when two have
the same curves in that cooling.

Each cooling may have a profile chosen for it ("fan_profile_for": {cooling
id: name}): the one put in force when the machine goes into that cooling.
Put in force in a cooling chooses it for that cooling; one can be chosen
for another cooling without writing anything.
"""

from __future__ import annotations

from hydroc.lpp.events import AIR
from hydroc.performance.fans import CurveError, as_lists, check
from vendors.models import FanCurves

KEY = "fan_profiles"           # profile: the user's
LAST_KEY = "fan_profile"       # profile: the one last put in force
FOR_KEY = "fan_profile_for"    # profile: {cooling id: the one chosen for it}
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


def _blocks(raw) -> dict:
    blocks = raw.get("cooling") if isinstance(raw, dict) else None
    return blocks if isinstance(blocks, dict) else {}


def _raw_in(raw: dict, cooling: str):
    """A saved profile's curves in `cooling`: its own, else its air ones,
    else the flat ones saved before there were coolings."""
    blocks = _blocks(raw)
    for c in (cooling, AIR.id):
        if isinstance(blocks.get(c), dict):
            return blocks[c]
    return raw


def _mine(spec: FanCurves, profile: dict) -> dict[str, dict]:
    """The user's that fit this machine in every cooling they have."""
    out = {}
    for name, raw in (profile.get(KEY) or {}).items():
        if not isinstance(raw, dict):
            continue
        try:
            for b in list(_blocks(raw).values()) or [raw]:
                _curves(b, spec, name)
        except CurveError:
            continue
        out[name] = raw
    return out


def profiles(spec: FanCurves, profile: dict, cooling: str = AIR.id,
             coolings: list[str] | None = None) -> list[dict]:
    """[{name, builtin, curves, cooling}]: the machine's first, then the
    user's. `curves` are those in `cooling`; `cooling` has them in each of
    `coolings`."""
    coolings = coolings or [cooling]
    out = []
    for name, curves in spec.presets.items():
        lists = {f: as_lists(pts) for f, pts in curves.items()}
        out.append({"name": name, "builtin": True, "curves": lists,
                    "cooling": {c: lists for c in coolings}})
    for name, raw in _mine(spec, profile).items():
        out.append({"name": name, "builtin": False,
                    "curves": _curves(_raw_in(raw, cooling), spec, name),
                    "cooling": {c: _curves(_raw_in(raw, c), spec, name) for c in coolings}})
    return out


def curves_of(spec: FanCurves, profile: dict, name: str, cooling: str) -> Curves | None:
    """The curves profile `name` puts in force in `cooling`, or None."""
    return next((p["curves"] for p in profiles(spec, profile, cooling)
                 if p["name"] == name), None)


def active(spec: FanCurves, profile: dict, in_force: dict,
           cooling: str = AIR.id) -> str | None:
    """The profile whose curves in `cooling` are `in_force` ({fan: points}),
    or None. Two alike: the one last put in force, else the first."""
    want = {f: [list(p) for p in in_force.get(f) or []] for f in spec.fans}
    alike = [p["name"] for p in profiles(spec, profile, cooling) if p["curves"] == want]
    if not alike:
        return None
    last = profile.get(LAST_KEY)
    return last if last in alike else alike[0]


def chosen(spec: FanCurves, profile: dict, cooling: str) -> str | None:
    """The profile chosen for `cooling`, while it's still one."""
    name = (profile.get(FOR_KEY) or {}).get(cooling)
    return name if any(p["name"] == name for p in profiles(spec, profile)) else None


def choose(spec: FanCurves, profile: dict, name: str, cooling: str) -> dict:
    """`profile` (a copy) with `name` the profile for `cooling`."""
    if not any(p["name"] == name for p in profiles(spec, profile)):
        raise CurveError(f"unknown fan profile {name!r}")
    return {**profile, FOR_KEY: {**(profile.get(FOR_KEY) or {}), cooling: name}}


def to_follow(spec: FanCurves, profile: dict, in_force: dict | None, *,
              was: str | None, now: str, coolings: list[str]) -> str | None:
    """The profile to put in force on going from cooling `was` to `now`:
    the one chosen for `now`, else the one running, by its curves in `was`;
    either only if its curves in `now` aren't in force already.
    `was` None (at start, the cooling before unknown): a profile running by
    its curves in another cooling, and only if none is by those in `now`.
    None for nothing to do: the fans the system's (`in_force` None), or
    curves that are no profile's and no profile chosen."""
    if in_force is None:
        return None
    want = {f: [list(p) for p in in_force.get(f) or []] for f in spec.fans}
    pick = chosen(spec, profile, now)
    if pick is not None:
        return None if curves_of(spec, profile, pick, now) == want else pick
    if was is None:
        if active(spec, profile, in_force, now) is not None:
            return None
        return next((name for c in coolings if c != now
                     if (name := active(spec, profile, in_force, c)) is not None), None)
    name = active(spec, profile, in_force, was)
    if name is None:
        return None
    return None if curves_of(spec, profile, name, now) == want else name


def _name(raw, spec: FanCurves) -> str:
    name = " ".join(str(raw or "").split())
    if not name:
        raise CurveError("a fan profile needs a name")
    if len(name) > NAME_MAX:
        raise CurveError(f"a name is at most {NAME_MAX} characters")
    if any(n.casefold() == name.casefold() for n in spec.presets):
        raise CurveError(f"{name!r} is one of the machine's own; pick another name")
    return name


def save(spec: FanCurves, profile: dict, name, curves, *, cooling: str | None,
         coolings: list[str], new: bool = False) -> tuple[dict, str]:
    """`profile` (a copy) with `curves` saved as `name`, for `cooling`, or
    for every one of `coolings` if None; and the name as saved. A new
    profile takes them in every cooling; one of the user's keeps its curves
    in the others. `new`: refused if `name` is taken."""
    name = _name(name, spec)
    checked = _curves(curves, spec, name)
    saved = {n: r for n, r in (profile.get(KEY) or {}).items() if isinstance(r, dict)}
    was = next((r for n, r in saved.items() if n.casefold() == name.casefold()), None)
    if new and was is not None:
        raise CurveError(f"there's a profile named {name!r} already: pick another name")
    blocks = {}
    if was is not None:
        for c in dict.fromkeys([*coolings, *_blocks(was)]):
            try:
                blocks[c] = _curves(_raw_in(was, c), spec, name)
            except CurveError:
                continue                 # a set that no longer fits is replaced
    for c in ([cooling] if cooling else coolings):
        blocks[c] = checked
    for c in coolings:
        blocks.setdefault(c, checked)
    mine = {n: r for n, r in saved.items() if n.casefold() != name.casefold()}
    mine[name] = {"cooling": blocks}
    return {**profile, KEY: mine}, name


def rename(spec: FanCurves, profile: dict, name: str, to) -> tuple[dict, str]:
    """`profile` (a copy) with the user's profile `name` called `to`, in
    its place, and still the one chosen or last put in force where it
    was; and the new name as saved."""
    mine = dict(profile.get(KEY) or {})
    if name not in mine:
        raise CurveError("only your own fan profiles can be renamed")
    to = _name(to, spec)
    if any(n.casefold() == to.casefold() for n in mine if n != name):
        raise CurveError(f"there's a profile named {to!r} already: pick another name")
    swap = {name: to}
    out = {**profile, KEY: {swap.get(n, n): r for n, r in mine.items()},
           FOR_KEY: {c: swap.get(n, n) for c, n in (profile.get(FOR_KEY) or {}).items()}}
    if out.get(LAST_KEY) == name:
        out[LAST_KEY] = to
    return out, to


def delete(profile: dict, name: str) -> dict:
    mine = dict(profile.get(KEY) or {})
    if name not in mine:
        raise CurveError("only your own fan profiles can be deleted")
    del mine[name]
    out = {**profile, KEY: mine,
           FOR_KEY: {c: n for c, n in (profile.get(FOR_KEY) or {}).items() if n != name}}
    if out.get(LAST_KEY) == name:
        out.pop(LAST_KEY)
    return out
