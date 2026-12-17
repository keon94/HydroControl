# SPDX-License-Identifier: MIT
"""
hydroc.support.stats — the live figures a client shows: the app's
Statistics pane and the tray icon's tooltip, from one definition.

Each figure is read from the telemetry (hydroc/core/hardware.py, and
hydroc/gpu/readings.py when asked), from what the service last set the
cooler to, or from where charging stops. STATS is every figure, in the order
shown; GROUPS its sections, in that order.
"""

from __future__ import annotations

from collections.abc import Callable

from hydroc.support.models import Figures, Stat

GPU, DOCK = "gpu", "dock"
POWER_SOURCES = {"ac": "AC", "usbc": "USB-C", "battery": "Battery"}
NONE = "—"
LAST_SET = "what the service last set: the cooler reports nothing back"


def _fig(v, unit: str, places: int = 0) -> str:
    return NONE if v is None else f"{float(v):.{places}f} {unit}"


def _tel(key: str, unit: str, places: int = 0) -> Callable[[Figures], str]:
    return lambda f: _fig(f.tel.get(key), unit, places)


def _gpu(key: str, unit: str, places: int = 0) -> Callable[[Figures], str]:
    """One of the GPU's own figures: none while it sleeps, and says so."""
    def read(f: Figures) -> str:
        v, state = f.tel.get(key), f.tel.get("gpu_state")
        return "asleep" if v is None and state not in (None, "active") else _fig(v, unit, places)
    return read


def _duty(key: str) -> Callable[[Figures], str]:
    """A fan's duty, from the EC's PWM (0-255)."""
    return lambda f: _fig(None if f.tel.get(key) is None else f.tel[key] / 255 * 100, "%")


def _dock(read: Callable[[dict], str]) -> Callable[[Figures], str]:
    return lambda f: read(f.dock) if f.dock.get("present") else "not connected"


def _pump(dock: dict) -> str:
    p = dock.get("pump")
    return str(p).replace("_", " ").capitalize() if p else NONE


def _hours(h: float) -> str:
    m = round(h * 60)
    return f"{m // 60}:{m % 60:02d}"


def _charge_mah(t: dict) -> float | None:
    """The charge now: carried forward between the EC's steps, else as it
    reported it."""
    est = t.get("est_charge_mah")
    return est if est is not None else t.get("charge_now_mah")


def _rate_ma(t: dict) -> float | None:
    """mA into (+) or out of (−) the battery: averaged over the EC's steps,
    else its own current, signed by its status."""
    if t.get("est_rate_ma") is not None:
        return t["est_rate_ma"]
    if t.get("current_ma") is None:
        return None
    return {"Charging": 1, "Discharging": -1}.get(t.get("status"), 0) * t["current_ma"]


def _wh(mah: float, t: dict) -> float:
    """mAh as Wh at the pack's design voltage, as the battery reports no
    energy of its own."""
    return mah * t["voltage_design_mv"] / 1e6


def battery_rate(f: Figures) -> str:
    """Energy into (+) or out of (−) the battery, an hour and a minute."""
    t, ma = f.tel, _rate_ma(f.tel)
    if ma is None or not t.get("voltage_design_mv"):
        return NONE
    w = _wh(ma, t)
    sign = "+" if w > 0 else "−" if w < 0 else ""
    return f"{sign}{abs(w):.2f} Wh/h, {sign}{abs(w) / 60:.2f} Wh/m"


def battery_charge(f: Figures) -> str:
    """The charge in percent (the EC's), and in Wh now and when full."""
    t = f.tel
    if t.get("capacity_pct") is None:
        return NONE
    now, full = _charge_mah(t), t.get("charge_full_mah")
    if not (t.get("voltage_design_mv") and now is not None and full):
        return f"{t['capacity_pct']} %"
    return f"{t['capacity_pct']} % ({_wh(now, t):.2f} Wh/{_wh(full, t):.2f} Wh)"


def battery_left(f: Figures) -> str:
    """Hours:minutes at the rate now: to empty while discharging, to where
    charging stops while charging. Neither while it does neither."""
    t = f.tel
    ma, now = _rate_ma(t), _charge_mah(t)
    if not ma or now is None:
        return NONE
    if ma < 0:
        return _hours(now / -ma)
    if not t.get("charge_full_mah"):
        return NONE
    to = t["charge_full_mah"] * f.charge_stop / 100 - now
    return _hours(to / ma) if to > 0 else NONE


STATS: tuple[Stat, ...] = (
    Stat("cpu_mhz", "CPU", "Clock", _tel("cpu_mhz", "MHz")),
    Stat("cpu_temp", "CPU", "Temp", _tel("cpu_temp_c", "°C")),
    Stat("cpu_load", "CPU", "Load", _tel("cpu_load_pct", "%")),
    Stat("cpu_power", "CPU", "Power", _tel("package_w", "W", 1)),
    Stat("gpu_core", "GPU", "Core", _gpu("gpu_core_mhz", "MHz"), needs=GPU),
    Stat("gpu_mem", "GPU", "Memory", _gpu("gpu_mem_mhz", "MHz"), needs=GPU),
    Stat("gpu_load", "GPU", "Load", _gpu("gpu_load_pct", "%"), needs=GPU),
    Stat("gpu_power", "GPU", "Power", _gpu("gpu_power_w", "W", 1), needs=GPU),
    Stat("gpu_temp", "GPU", "Temp", _tel("gpu_temp_c", "°C")),
    Stat("fan_cpu", "Fans", "CPU", _duty("pwm1")),
    Stat("fan_gpu", "Fans", "GPU", _duty("pwm2")),
    Stat("dock_fan", "Cooler", "Fan", _dock(lambda d: _fig(d.get("fan"), "%")),
         why=LAST_SET, needs=DOCK),
    Stat("dock_pump", "Cooler", "Pump", _dock(_pump), why=LAST_SET, needs=DOCK),
    Stat("power_source", "Power", "On",
         lambda f: POWER_SOURCES.get(f.tel.get("power_source"), NONE)),
    Stat("battery_rate", "Power", "Rate", battery_rate,
         why="into the battery (+) or out of it (−), in Wh an hour and a minute: "
             "averaged over the steps the EC reports the charge in"),
    Stat("battery_pct", "Power", "Battery", battery_charge,
         why="the charge now and when full, in Wh at the pack's design voltage; "
             "carried forward at the rate between the EC's steps"),
    Stat("battery_left", "Power", "Time left", battery_left,
         head=lambda f: "To full" if f.tel.get("status") == "Charging" else "To empty",
         why="at the rate: to empty while it drains; "
             "while it charges, to where the charge mode stops"),
)
BY_ID = {s.id: s for s in STATS}
GROUPS = list(dict.fromkeys(s.group for s in STATS))


def pick(items: str) -> list[Stat]:
    """The figures a comma-separated list names, in their own order; all of
    them for an empty list. Names it doesn't know are passed over."""
    if not items:
        return list(STATS)
    wanted = set(items.split(","))
    return [s for s in STATS if s.id in wanted]


def catalog() -> dict:
    """Every figure, as offered, and the sections they fall in."""
    return {"groups": GROUPS, "stats": [s.describe() for s in STATS]}
