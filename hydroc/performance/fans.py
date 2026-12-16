# SPDX-License-Identifier: MIT
"""Fan curves as the engine checks them, whatever machine they go to.

A curve is a list of [up °C, down °C, duty %] points: the duty from `up`
rising, kept until the temperature falls back below `down`. The shape and
limits are the machine's (FanCurves, from its class); what makes a curve
safe to hand to the fans is the same everywhere, and is here, so a bad one
is refused before any class sees it:

- between min_points and max_points points;
- temperatures ascending, each within 0..max_temp_c, every `down` below its
  `up` (no hysteresis is a fan that hunts);
- duty never falling as the temperature rises, from the machine's floor to
  100 %, except the first point, which may be 0: fans stopped below the
  first threshold, as the firmware's own curves do at idle.
"""

from __future__ import annotations

from vendors.models import FanCurves, FanPoint


class CurveError(ValueError):
    """A curve that must not reach the fans. Says which point, and why."""


def check(raw, spec: FanCurves, label: str = "curve") -> tuple[FanPoint, ...]:
    """`raw` as FanPoints, or CurveError."""
    try:
        n = len(raw)
    except TypeError:
        raise CurveError(f"{label}: expected a list of points") from None
    if not spec.min_points <= n <= spec.max_points:
        span = (f"{spec.min_points}" if spec.min_points == spec.max_points
                else f"{spec.min_points}-{spec.max_points}")
        raise CurveError(f"{label}: {n} points; this machine takes {span}")
    out: list[FanPoint] = []
    for i, pt in enumerate(raw):
        try:
            up, down, duty = (int(x) for x in pt)
        except (TypeError, ValueError):
            raise CurveError(f"{label}[{i}]: expected [up °C, down °C, duty %]") from None
        if not 0 <= up <= spec.max_temp_c:
            raise CurveError(f"{label}[{i}]: {up} °C is outside 0-{spec.max_temp_c} °C")
        if not 0 <= down < up and not (i == 0 and up == down == 0):
            raise CurveError(f"{label}[{i}]: falls back at {down} °C, which must be "
                             f"below where it rises ({up} °C)")
        floor = 0 if i == 0 else spec.min_duty
        if i == 0 and 0 < duty < spec.min_duty:
            raise CurveError(f"{label}[0]: {duty} % is neither off (0) nor at "
                             f"least {spec.min_duty} %")
        if not floor <= duty <= 100:
            raise CurveError(f"{label}[{i}]: {duty} % is outside {spec.min_duty}-100 %. "
                             f"Below the floor is a fan stopped at the wrong temperature")
        if out and up <= out[-1].up_c:
            raise CurveError(f"{label}[{i}]: {up} °C is not above the point before "
                             f"({out[-1].up_c} °C)")
        if out and duty < out[-1].duty:
            raise CurveError(f"{label}[{i}]: {duty} % is below the point before "
                             f"({out[-1].duty} %): hotter must never be slower")
        out.append(FanPoint(up, down, duty))
    return tuple(out)


def as_lists(points) -> list[list[int]]:
    """FanPoints as the profile and the UI hold them."""
    return [[p.up_c, p.down_c, p.duty] for p in points]


# -- named curves: the machine's own, and the user's -------------------------
#
# A fan profile is a curve for every fan, under a name. The machine's come
# from its class (FanCurves.presets); the user's live in the profile under
# "fan_profiles", {name: {fan: [[up, down, duty], ...]}}, and are checked
# against the machine's limits when saved and again when read: one saved on
# another machine, or before a limit changed, isn't offered.

PROFILES_KEY = "fan_profiles"
NAME_MAX = 40


def _curves(raw, spec: FanCurves, label: str) -> dict[str, list[list[int]]]:
    if not isinstance(raw, dict):
        raise CurveError(f"{label}: expected a curve for each of {list(spec.fans)}")
    missing = [f for f in spec.fans if f not in raw]
    if missing:
        raise CurveError(f"{label}: no curve for {', '.join(missing)}")
    return {f: as_lists(check(raw[f], spec, f"{label} {f}")) for f in spec.fans}


def profiles(spec: FanCurves, profile: dict) -> list[dict]:
    """[{name, builtin, curves}]: the machine's first, then the user's."""
    out = [{"name": name, "builtin": True,
            "curves": {f: as_lists(pts) for f, pts in curves.items()}}
           for name, curves in spec.presets.items()]
    for name, raw in (profile.get(PROFILES_KEY) or {}).items():
        try:
            out.append({"name": name, "builtin": False,
                        "curves": _curves(raw, spec, name)})
        except CurveError:
            continue
    return out


def active(spec: FanCurves, profile: dict, in_force: dict) -> str | None:
    """The profile whose curves are `in_force` ({fan: points}), or None."""
    want = {f: [list(p) for p in in_force.get(f) or []] for f in spec.fans}
    for p in profiles(spec, profile):
        if p["curves"] == want:
            return p["name"]
    return None


def save_curves(spec: FanCurves, profile: dict, name, curves) -> dict:
    """`profile` with `curves` saved as `name` (a copy). A name of the
    machine's own can't be reused; one of the user's is replaced."""
    name = " ".join(str(name or "").split())
    if not name:
        raise CurveError("a fan profile needs a name")
    if len(name) > NAME_MAX:
        raise CurveError(f"a name is at most {NAME_MAX} characters")
    if any(n.casefold() == name.casefold() for n in spec.presets):
        raise CurveError(f"{name!r} is one of the machine's own; pick another name")
    checked = _curves(curves, spec, name)
    mine = {n: c for n, c in (profile.get(PROFILES_KEY) or {}).items()
            if n.casefold() != name.casefold()}
    mine[name] = checked
    return {**profile, PROFILES_KEY: mine}


def delete_curves(profile: dict, name: str) -> dict:
    mine = dict(profile.get(PROFILES_KEY) or {})
    if name not in mine:
        raise CurveError("only your own fan profiles can be deleted")
    del mine[name]
    return {**profile, PROFILES_KEY: mine}
