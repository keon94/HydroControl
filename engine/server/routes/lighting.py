# SPDX-License-Identifier: MIT
"""
engine.server.routes.lighting — the keyboard's RGB and the lightbar.
"""

from __future__ import annotations

from engine.battery import dimming
from engine.lighting import rgb
from engine.server.daemon import Daemon
from engine.server.deps import DaemonDep
from engine.server.models.base import Done
from engine.server.models.lighting import (Lightbar, LightbarApplied, Effect, EffectApplied,
                                           PerKey, PerKeyApplied, RgbStatus)
from engine.server.routing import router

routes = router("lighting")


@routes.get("/api/rgb/status")
def status() -> RgbStatus:
    kb_ok, kb_why = rgb.keyboard_available()
    cb_ok, cb_why = rgb.lightbar_available()
    return RgbStatus(keyboard=kb_ok, keyboard_error=kb_why, lightbar=cb_ok, lightbar_error=cb_why)


@routes.get("/api/rgb/effects")
def effects() -> dict[str, list[str]]:
    """The settings each keyboard effect takes, by effect."""
    return rgb.effect_params()


@routes.post("/api/rgb/perkey")
def per_key(d: DaemonDep, body: PerKey) -> PerKeyApplied:
    res = rgb.apply_per_key(body.colors, brightness=body.brightness,
                            save=body.save, correct=body.correct)
    _remember_brightness(d, res, body.brightness)
    return PerKeyApplied.model_validate(res)


@routes.post("/api/rgb/effect")
def effect(d: DaemonDep, body: Effect) -> EffectApplied:
    res = rgb.apply_effect(body.name, speed=body.speed, brightness=body.brightness,
                           color_idx=body.color_idx, direction_idx=body.direction_idx,
                           save=body.save, reactive=body.reactive)
    _remember_brightness(d, res, body.brightness)
    return EffectApplied.model_validate(res)


@routes.post("/api/rgb/off")
def off(d: DaemonDep) -> Done:
    """Off, recorded as level 0, so battery lighting and waking leave it dark."""
    res = rgb.turn_off()
    _remember_brightness(d, res, 0)
    return Done.model_validate(res)


@routes.post("/api/rgb/lightbar")
def lightbar(d: DaemonDep, body: Lightbar) -> LightbarApplied:
    """The bar set, and recorded as intent, as /api/apply does: it is
    volatile and reports nothing back, so the profile is the only place the
    setting survives a power cycle."""
    result = rgb.lightbar(body.mode, hexcol=body.color, brightness=body.brightness,
                         speed=body.speed)
    if result.get("ok"):
        chosen = {"lightbar_mode": body.mode, "lightbar_color": body.color,
                  "lightbar_brightness": body.brightness, "lightbar_speed": body.speed}
        try:
            result["persisted"] = d.update(lambda profile: {**profile, **chosen})
        except OSError as e:
            result["persisted"] = f"failed: {e}"
    return LightbarApplied.model_validate(result)


def _remember_brightness(d: Daemon, result: dict, value: int | None) -> None:
    """The keyboard level the user applied, kept for battery lighting to put
    back: the keyboard's own readback can't be trusted (engine.battery.dimming)."""
    if value is None or not result.get("ok") or not 0 <= value <= dimming.KEYBOARD_MAX:
        return
    try:
        d.update(lambda profile: {**profile, "kb_brightness": value})
    except OSError:
        pass
