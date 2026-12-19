# SPDX-License-Identifier: MIT
"""
engine.server.models.dock — the cooling dock, through its link: its state,
its curves and light, and the named dock profiles.
"""

from __future__ import annotations

from typing import Any, ClassVar

from pydantic import Field, model_validator

from engine.dock.address import PATTERN as ADDRESS_PATTERN

from engine.server.models.base import ApiModel, Request


class _Step(Request):
    """A point of a dock curve; the engine's form is [temp_c, value]."""

    VALUE: ClassVar[str]
    temp_c: int

    @model_validator(mode="before")
    @classmethod
    def _from_list(cls, raw: Any) -> Any:
        if isinstance(raw, (list, tuple)) and len(raw) == 2:
            return {"temp_c": raw[0], cls.VALUE: raw[1]}
        return raw

    def engine(self) -> list:
        return [self.temp_c, getattr(self, self.VALUE)]


class FanStep(_Step):
    """The dock's fan at `duty` percent from `temp_c` up."""

    VALUE: ClassVar[str] = "duty"
    duty: int


class PumpStep(_Step):
    """The dock's pump at `mode` (one of its pump_modes) from `temp_c` up."""

    VALUE: ClassVar[str] = "mode"
    mode: str


class FanCurve(Request):
    """Steps by temperature, rising; it steps down `hysteresis_c` below."""

    points: list[FanStep]
    hysteresis_c: int

    def engine(self) -> dict:
        return {"points": [p.engine() for p in self.points], "hysteresis_c": self.hysteresis_c}


class PumpCurve(Request):
    points: list[PumpStep]
    hysteresis_c: int

    def engine(self) -> dict:
        return {"points": [p.engine() for p in self.points], "hysteresis_c": self.hysteresis_c}


class Range(ApiModel):
    """An inclusive range; the engine's form is [min, max]."""

    min: int
    max: int

    @model_validator(mode="before")
    @classmethod
    def _from_list(cls, raw: Any) -> Any:
        if isinstance(raw, (list, tuple)) and len(raw) == 2:
            return {"min": raw[0], "max": raw[1]}
        return raw


class DockDefaults(ApiModel):
    """What the dock runs at with no curve of ours, and the curves offered
    to start from."""

    fan: int
    pump: str
    fan_curve: FanCurve
    pump_curve: PumpCurve


class CurveLimits(ApiModel):
    temp_min_c: int
    temp_max_c: int
    max_points: int
    hysteresis_max_c: int
    pump_off_max_c: int


class Notification(ApiModel):
    """A message the dock sent: when (seconds since the epoch), its bytes."""

    t: float
    hex: str
    len: int


class Light(Request):
    """The dock's light: "system", "off" or one of its effects, with
    `color` (#RRGGBB) for an effect."""

    effect: str
    color: str | None = None


class LightEffect(ApiModel):
    """An effect the dock's light runs; `own_colors`: the colour is ignored."""

    name: str
    label: str
    own_colors: bool


class Priming(ApiModel):
    """The fill routine, running: how far along, in seconds."""

    elapsed_s: float
    total_s: float


class Dock(ApiModel):
    """The dock's link and, when it runs, the dock as last heard: present
    or not, its fan and pump, the curves in force (None: the system's),
    the light, the flow meter, the fill routine. Its writes can't be
    confirmed: they are what was asked (`verified` false)."""

    ok: bool
    running: bool
    error: str | None = None
    present: bool | None = None
    held: bool | None = None
    address: str | None = None
    pinned: str | None = None
    fan: int | None = None
    pump: str | None = None
    pump_modes: list[str] | None = None
    pump_volts: dict[str, float] | None = None
    pump_off: str | None = None
    pump_caution: dict[str, str] | None = None
    fan_range: Range | None = None
    fan_curve: FanCurve | None = None
    pump_curve: PumpCurve | None = None
    defaults: DockDefaults | None = None
    limits: CurveLimits | None = None
    temp_c: float | None = None
    temp_error: str | None = None
    uptime: float | None = None
    last_error: str | None = None
    last_notification: str | None = None
    notifications: list[Notification] | None = None
    flow: bool | None = None
    flow_since: float | None = None
    can_prime: bool | None = None
    light: Light | None = None
    light_effects: list[LightEffect] | None = None
    unit: str | None = None
    light_default: Light | None = None
    priming: Priming | None = None
    verified: bool | None = None


class Prime(Request):
    cancel: bool = False


class DockAddress(Request):
    """The dock's Bluetooth address to pin, XX:XX:XX:XX:XX:XX in hex
    digits; None unpins it, and the link finds the dock itself."""

    address: str | None = Field(default=None, pattern=ADDRESS_PATTERN)


class DockProfile(ApiModel):
    """A fan and a pump curve under a name; None: the system's."""

    name: str
    builtin: bool
    fan: FanCurve | None = None
    pump: PumpCurve | None = None


class DockProfiles(ApiModel):
    """The dock profiles, the one last sent to the dock, and the limits a
    curve is made within; absent where the machine has no dock."""

    supported: bool
    profiles: list[DockProfile]
    in_force: str | None = None
    fan_range: Range | None = None
    pump_modes: list[str] | None = None
    pump_off: str | None = None


class DockEdited(DockProfiles):
    """After a change: the profile's name after it and, when it was the
    one in force, whether the dock took it (`live`)."""

    ok: bool
    name: str
    live: bool | None = None


class DockProfileSave(Request):
    """Save `fan` and `pump` (None: the system's) as `name`; `new`: refuse
    if the name is taken."""

    name: str
    fan: FanCurve | None = None
    pump: PumpCurve | None = None
    new: bool = False


class DockProfileRename(Request):
    name: str
    to: str


class DockProfileName(Request):
    name: str
