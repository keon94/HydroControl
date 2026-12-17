# SPDX-License-Identifier: MIT
"""
hydroc.lpp.curves — the cooling dock's fan and pump as curves of
temperature.

The dock has no temperature of its own to go by, and no curve: it runs at
what it was last told. So the curves are ours, followed by the daemon
(hydroc.lpp.service), against the hotter of the CPU and the GPU, since the
water cools both.

Each of the fan and the pump is the system's or a curve:

  * the system's: nothing is sent. The dock runs at what its connect
    sequence sets (the adapter's default_fan and default_pump), or at what
    other software tells it;
  * a curve: points [°C, value], whole degrees from 30 to 100, at most 16.
    The fan's values are percents, joined by straight lines; the pump's are
    its modes (the adapter's pump_modes, lowest to highest), each in force
    from its point up to the next. Hotter is never slower: neither may fall
    as the temperature rises. Below the first point the first value holds,
    above the last the last.

The temperature a curve is read at rises with the machine at once, but
falls only once the machine is the curve's hysteresis below it (0 to
HYSTERESIS_MAX_C, HYSTERESIS_C unless set): a fan or pump at a point's
edge would otherwise hunt up and down.

Pure: what to send, never the sending.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from hydroc.lpp.models import Curve, CurvePoint, DockCurves

TEMP_MIN_C, TEMP_MAX_C = 30, 100
MAX_POINTS = 16
HYSTERESIS_C = 3                        # what a curve starts with
HYSTERESIS_MAX_C = 15
PUMP_OFF_MAX_C = 75            # a stopped pump must be started again by here
FAN, PUMP = "fan", "pump"
SENSORS = ("cpu_temp", "gpu_temp")      # the readings the curves go by
FAN_KEY, PUMP_KEY = "fan_curve", "pump_curve"   # the state file's


class CurveError(ValueError):
    """A curve that must not reach the dock. Says which point, and why."""


def _curve(raw, label: str, value, order) -> Curve:
    """{"points": [[°C, value], ...], "hysteresis_c": n}; a bare list of
    points takes HYSTERESIS_C."""
    hyst = HYSTERESIS_C
    if isinstance(raw, dict):
        hyst = raw.get("hysteresis_c", HYSTERESIS_C)
        if isinstance(hyst, bool) or not isinstance(hyst, int) \
                or not 0 <= hyst <= HYSTERESIS_MAX_C:
            raise CurveError(f"{label}: hysteresis {hyst!r}; a whole number of "
                             f"degrees from 0 to {HYSTERESIS_MAX_C}")
        raw = raw.get("points")
    return Curve(_points(raw, label, value, order), hyst)


def _points(raw, label: str, value, order) -> tuple[CurvePoint, ...]:
    if not isinstance(raw, (list, tuple)):
        raise CurveError(f"{label}: expected a list of [°C, value] points")
    if not 1 <= len(raw) <= MAX_POINTS:
        raise CurveError(f"{label}: {len(raw)} points; from 1 to {MAX_POINTS}")
    out: list[CurvePoint] = []
    for i, pt in enumerate(raw):
        if not isinstance(pt, (list, tuple)) or len(pt) != 2:
            raise CurveError(f"{label}[{i}]: expected [°C, value]")
        t, v = pt
        if isinstance(t, bool) or not isinstance(t, int):
            raise CurveError(f"{label}[{i}]: {t!r} is not a whole degree")
        if not TEMP_MIN_C <= t <= TEMP_MAX_C:
            raise CurveError(f"{label}[{i}]: {t} °C is outside {TEMP_MIN_C}-{TEMP_MAX_C} °C")
        if out and t <= out[-1].temp_c:
            raise CurveError(f"{label}[{i}]: {t} °C is not above the point before "
                             f"({out[-1].temp_c} °C)")
        v = value(v, f"{label}[{i}]")
        if out and order(v) < order(out[-1].value):
            raise CurveError(f"{label}[{i}]: {v} is below the point before "
                             f"({out[-1].value}): hotter must never be slower")
        out.append(CurvePoint(t, v))
    return tuple(out)


def check_fan(raw, fan_range: Sequence[int] = (0, 100)) -> Curve:
    """`raw` as the fan's curve, or CurveError."""
    lo, hi = fan_range

    def value(v, where):
        if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
            raise CurveError(f"{where}: {v!r} is not a percent from {lo} to {hi}")
        return v
    return _curve(raw, FAN, value, lambda v: v)


def check_pump(raw, modes: Sequence[str], off: str | None = None) -> Curve:
    """`raw` as the pump's curve, or CurveError. `modes`: lowest first;
    `off`, the one that stops the pump, if there is one.

    A stopped pump is for the cool end only: a curve may not end on it, and
    must start the pump again by PUMP_OFF_MAX_C."""
    def value(v, where):
        if v not in modes:
            raise CurveError(f"{where}: {v!r} is not one of {', '.join(modes)}")
        return v
    curve = _curve(raw, PUMP, value, modes.index)
    if off is not None and any(p.value == off for p in curve.points):
        if curve.points[-1].value == off:
            raise CurveError(f"{PUMP}: ends with the pump {off}, so it would stay {off} "
                             f"however hot it gets")
        on = next(p for p in curve.points if p.value != off)
        if on.temp_c > PUMP_OFF_MAX_C:
            raise CurveError(f"{PUMP}: {off} up to {on.temp_c} °C; it must be on again "
                             f"by {PUMP_OFF_MAX_C} °C")
    return curve


def fan_at(points: Sequence[CurvePoint], t: float) -> int:
    """The fan's percent at `t` °C: on the line between the points."""
    if t <= points[0].temp_c:
        return points[0].value
    for a, b in zip(points, points[1:]):
        if t <= b.temp_c:
            return round(a.value + (b.value - a.value) * (t - a.temp_c) / (b.temp_c - a.temp_c))
    return points[-1].value


def pump_at(points: Sequence[CurvePoint], t: float) -> str:
    """The pump's mode at `t` °C: the last point's at or below it."""
    out = points[0].value
    for p in points:
        if p.temp_c <= t:
            out = p.value
    return out


def default_fan() -> Curve:
    """What a fan curve starts as."""
    return Curve(tuple(CurvePoint(t, v) for t, v in
                       ((30, 30), (50, 40), (65, 60), (80, 85), (90, 100))), HYSTERESIS_C)


def default_pump(modes: Sequence[str], off: str | None = None) -> Curve:
    """What a pump curve starts as: each mode, lowest first, from 30 °C
    to 85 °C, evenly. Never `off`: stopping the pump is a choice."""
    modes = [m for m in modes if m != off]
    if len(modes) == 1:
        return Curve((CurvePoint(TEMP_MIN_C, modes[0]),), HYSTERESIS_C)
    step = (85 - TEMP_MIN_C) / (len(modes) - 1)
    return Curve(tuple(CurvePoint(TEMP_MIN_C + round(i * step), m)
                       for i, m in enumerate(modes)), HYSTERESIS_C)


def hottest(readings: Iterable) -> float | None:
    """The hotter of the CPU and the GPU, from the machine's sensors(); None
    if neither can be read."""
    vals = [r.value for r in readings if r.id in SENSORS and r.value is not None]
    return max(vals) if vals else None


def as_dict(curve: Curve | None) -> dict | None:
    """A curve as the state file and the API hold it; None: the system's."""
    if curve is None:
        return None
    return {"points": [[p.temp_c, p.value] for p in curve.points],
            "hysteresis_c": curve.hysteresis_c}


def from_state(saved: dict, fan_range: Sequence[int], modes: Sequence[str],
               pump_mode_of=lambda code: None,
               pump_off: str | None = None) -> tuple[DockCurves, list[str]]:
    """The curves the state file holds, and what in it was refused (each
    refused one is the system's).

    A file from before there were curves holds a fixed "fan" and "pump":
    each becomes a curve flat at that value, so the dock runs as it did."""
    problems: list[str] = []

    def one(key, legacy, check, flat):
        raw = saved.get(key)
        if raw is None and key not in saved and legacy is not None:
            raw = [[TEMP_MIN_C, flat(legacy)]] if flat(legacy) is not None else None
        if raw is None:
            return None
        try:
            return check(raw)
        except CurveError as e:
            problems.append(str(e))
            return None

    def flat_pump(v):
        if v in modes:
            return v
        return pump_mode_of(v) if isinstance(v, int) else None   # a raw code, older still

    def flat_fan(v):
        return max(fan_range[0], min(fan_range[1], v)) if isinstance(v, int) else None

    fan = one(FAN_KEY, saved.get("fan"), lambda r: check_fan(r, fan_range), flat_fan)
    pump = one(PUMP_KEY, saved.get("pump"), lambda r: check_pump(r, modes, pump_off), flat_pump)
    return DockCurves(fan, pump), problems


def to_state(curves: DockCurves) -> dict:
    return {FAN_KEY: as_dict(curves.fan), PUMP_KEY: as_dict(curves.pump)}


class Follower:
    """What the dock should run at, as the temperature moves. Each curve
    has its own temperature it's read at, as each has its own hysteresis."""

    def __init__(self) -> None:
        self.ref: dict[str, float] = {}     # by FAN / PUMP

    def temp(self, which: str, t: float, hysteresis_c: int) -> float:
        """Up at once; down only once `t` is `hysteresis_c` below."""
        was = self.ref.get(which)
        self.ref[which] = t if was is None else max(t, min(was, t + hysteresis_c))
        return self.ref[which]

    def targets(self, curves: DockCurves, t: float) -> tuple[int | None, str | None]:
        """(fan percent, pump mode) at `t`; None for one that's the system's."""
        fan = pump = None
        if curves.fan is not None:
            fan = fan_at(curves.fan.points, self.temp(FAN, t, curves.fan.hysteresis_c))
        if curves.pump is not None:
            pump = pump_at(curves.pump.points, self.temp(PUMP, t, curves.pump.hysteresis_c))
        return fan, pump
