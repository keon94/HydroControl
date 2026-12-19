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

