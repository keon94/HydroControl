# SPDX-License-Identifier: MIT
"""
engine.server.models.lighting — the keyboard's RGB and the lightbar.
"""

from __future__ import annotations

from engine.server.models.base import Done, Request, ApiModel


class RgbStatus(ApiModel):
    """Whether each light is there; why not, or what drives it."""

    keyboard: bool
    keyboard_error: str
    lightbar: bool
    lightbar_error: str


class PerKey(Request):
    """Colours by key id ("#RRGGBB"); `correct`: through the keyboard's
    colour correction; `save`: kept by the keyboard."""

    colors: dict[str, str] = {}
    brightness: int | None = None
    save: bool = False
    correct: bool = False


class PerKeyApplied(Done):
    """How many keys were set, and the ids no key has."""

    keys: int
    unmapped: list[str] | None = None
    saved: bool | None = None
    corrected: bool | None = None


class Effect(Request):
    """A keyboard effect; which settings it takes: /api/rgb/effects."""

    name: str = "rainbow"
    speed: int = 5
    brightness: int = 25
    color_idx: int = 8
    direction_idx: int = 1
    save: bool = False
    reactive: bool = False


class EffectApplied(Done):
    """The effect run, whether it reacts to keys, and why not if asked."""

    effect: str | None = None
    reactive: bool | None = None
    note: str | None = None


class Lightbar(Request):
    mode: str = "static"
    color: str = "#8CBF73"
    brightness: int = 100
    speed: int = 5


class LightbarApplied(Done):
    """The bar's mode, and where it was saved as intent (or why not)."""

    mode: str
    persisted: str | None = None
