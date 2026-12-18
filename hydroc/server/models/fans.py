# SPDX-License-Identifier: MIT
"""
hydroc.server.models.fans — the machine's fan curves and named fan profiles.
"""

from __future__ import annotations

from typing import Any

from pydantic import model_validator

from hydroc.server.models.base import ApiModel, Request
from hydroc.server.models.settings import FanPoint

CURVES = "curves"

Curves = dict[str, list[FanPoint]]                  # by fan: cpu, gpu


class FanProfile(ApiModel):
    """A named set of curves, one per fan; built-in ones can't be changed."""

    name: str
    builtin: bool
    curves: Curves


class FanCooling(ApiModel):
    id: str
    name: str


class FanCoolings(ApiModel):
    now: str
    kinds: list[FanCooling]


class Fans(ApiModel):
    """The curves' shape and limits and the machine's presets; whether
    they're the system's, or being read or written (`busy`); the curves in
    force by fan; the profiles of the cooling in force and of each cooling,
    and which is in force. Limits are None where the machine has no curves."""

    supported: bool
    why: str | None = None
    system: bool
    busy: str | None = None
    fans: list[str]
    presets: dict[str, Curves]
    min_duty: int | None = None
    max_temp_c: int | None = None
    min_points: int | None = None
    max_points: int | None = None
    note: str
    curves: dict[str, list[FanPoint] | None] | None = None
    profiles: list[FanProfile] | None = None
    by_cooling: dict[str, list[FanProfile]] | None = None
    active_profile: str | None = None
    cooling: FanCoolings | None = None

    @model_validator(mode="before")
    @classmethod
    def _curves(cls, raw: Any) -> Any:
        """The curves in force, which the engine gives by fan id beside the
        rest, under `curves`."""
        if not isinstance(raw, dict) or CURVES in raw or not raw.get("fans"):
            return raw
        out = {k: v for k, v in raw.items() if k not in raw["fans"]}
        return {**out, CURVES: {f: raw.get(f) for f in raw["fans"]}}


class FanEdited(Fans):
    """The fan profiles after a change: the profile's name after it, in
    which cooling, and, when it was the one in force, whether the fans took
    it (`live`)."""

    ok: bool
    name: str
    cooling_edited: str
    live: bool | None = None


class FanProfileSave(Request):
    """Save `curves` as `name`, in `cooling` (else the one in force);
    `new`: refuse if the name is taken."""

    name: str
    curves: Curves
    cooling: str | None = None
    new: bool = False


class FanProfileRename(Request):
    name: str
    to: str
    cooling: str | None = None


class FanProfileName(Request):
    name: str
    cooling: str | None = None
