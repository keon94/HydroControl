# SPDX-License-Identifier: MIT
"""
hydroc.server.routes.lighting — the keyboard's RGB and the chin bar.
"""

from __future__ import annotations

from pydantic import BaseModel

from hydroc.battery import dimming
from hydroc.lighting import rgb
from hydroc.server.daemon import Daemon
from hydroc.server.deps import DaemonDep
from hydroc.server.routing import router

routes = router()


@routes.get("/api/rgb/status")
def status() -> dict:
    kb_ok, kb_why = rgb.keyboard_available()
    cb_ok, cb_why = rgb.chinbar_available()
    return {"keyboard": kb_ok, "keyboard_error": kb_why,
            "chinbar": cb_ok, "chinbar_error": cb_why}


@routes.get("/api/rgb/effects")
def effects() -> dict:
    return rgb.effect_params()


class PerKey(BaseModel):
    colors: dict = {}
    brightness: int | None = None
    save: bool = False
    correct: bool = False


@routes.post("/api/rgb/perkey")
def per_key(d: DaemonDep, body: PerKey) -> dict:
    res = rgb.apply_per_key(body.colors, brightness=body.brightness,
                            save=body.save, correct=body.correct)
    _remember_brightness(d, res, body.brightness)
    return res


class Effect(BaseModel):
    name: str = "rainbow"
    speed: int = 5
    brightness: int = 25
    color_idx: int = 8
    direction_idx: int = 1
    save: bool = False
    reactive: bool = False


@routes.post("/api/rgb/effect")
def effect(d: DaemonDep, body: Effect) -> dict:
    res = rgb.apply_effect(body.name, speed=body.speed, brightness=body.brightness,
                           color_idx=body.color_idx, direction_idx=body.direction_idx,
                           save=body.save, reactive=body.reactive)
    _remember_brightness(d, res, body.brightness)
    return res


@routes.post("/api/rgb/off")
def off(d: DaemonDep) -> dict:
    """Off, recorded as level 0, so battery lighting and waking leave it dark."""
    res = rgb.turn_off()
    _remember_brightness(d, res, 0)
    return res


class ChinBar(BaseModel):
    mode: str = "static"
    color: str = "#8CBF73"
    brightness: int = 100
    speed: int = 5


@routes.post("/api/rgb/chinbar")
def chin_bar(d: DaemonDep, body: ChinBar) -> dict:
    """The bar set, and recorded as intent, as /api/apply does: it is
    volatile and reports nothing back, so the profile is the only place the
    setting survives a power cycle."""
    result = rgb.chinbar(body.mode, hexcol=body.color, brightness=body.brightness,
                         speed=body.speed)
    if result.get("ok"):
        profile, _ = d.load()
        profile.update({"chin_mode": body.mode, "chin_color": body.color,
                        "chin_brightness": body.brightness, "chin_speed": body.speed})
        try:
            result["persisted"] = d.save(profile)
        except OSError as e:
            result["persisted"] = f"failed: {e}"
    return result


def _remember_brightness(d: Daemon, result: dict, value: int | None) -> None:
    """The keyboard level the user applied, kept for battery lighting to put
    back: the keyboard's own readback can't be trusted (hydroc.battery.dimming)."""
    if value is None or not result.get("ok") or not 0 <= value <= dimming.KEYBOARD_MAX:
        return
    profile, _ = d.load()
    if profile.get("kb_brightness") != value:
        profile["kb_brightness"] = value
        try:
            d.save(profile)
        except OSError:
            pass
