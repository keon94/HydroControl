# SPDX-License-Identifier: MIT
"""
engine.server.models.settings — the machine's settings, as the hardware
holds them (State) and as the user asked for them (Settings), and the
shapes inside them: fan curve points, the CPU's range, a preset's tools.

The engine keeps a machine's toggles beside the other settings, by the
vendor's ids, and fan curve points as [up, down, duty]; the API gives the
toggles a map of their own and each point its names. `engine()` turns a
request back into what the engine takes.
"""

from __future__ import annotations

from typing import Any

from pydantic import model_validator

from engine.server.models.base import ApiModel, Request

TOGGLES = "toggles"


class FanPoint(Request):
    """The fan at `duty` percent from `up_c` up, until it falls below
    `down_c`."""

    up_c: int
    down_c: int
    duty: int

    @model_validator(mode="before")
    @classmethod
    def _from_list(cls, raw: Any) -> Any:
        if isinstance(raw, (list, tuple)) and len(raw) == 3:
            return dict(zip(("up_c", "down_c", "duty"), raw))
        return raw

    def engine(self) -> list[int]:
        return [self.up_c, self.down_c, self.duty]


class CpuFreq(Request):
    """The CPU's clock range, in MHz."""

    min: int
    max: int


class ToolUse(Request):
    """A tool a preset runs (config/app.yaml's), with its arguments."""

    name: str
    args: str


# A setting's value, in State, Settings, drift and changes: a toggle or
# switch, a number or an id, the CPU's range, a fan curve, or limits in
# watts by the machine's ids (CPU power). None is the firmware's own.
SettingValue = bool | int | str | CpuFreq | list[FanPoint] | dict[str, int] | list[ToolUse] | None


def _nest_toggles(model: type[ApiModel], raw: Any) -> Any:
    """The engine's flat settings with their toggles in a map: every key
    `model` doesn't declare is one (read_state() gives nothing else)."""
    if not isinstance(raw, dict) or TOGGLES in raw:
        return raw
    known = model.model_fields
    out = {k: v for k, v in raw.items() if k in known}
    toggles = {k: v for k, v in raw.items() if k not in known}
    if toggles:
        out[TOGGLES] = toggles
    return out


class State(ApiModel):
    """What the hardware holds. A key is there only when the machine has the
    setting; None when it has it but it couldn't be read, or it's the
    firmware's own."""

    charge_profile: str | None = None
    charge_threshold: int | None = None
    toggles: dict[str, bool | None] | None = None
    gpu_mode: str | None = None
    gpu_mode_supported: bool | None = None
    gpu_reboot_pending: bool | None = None
    native_mode: str | None = None
    fan_boost: bool | None = None
    cpu_power_w: dict[str, int] | None = None
    cpu_temp_offset_c: int | None = None
    gpu_ctgp_offset: int | None = None
    cpu_freq_mhz: CpuFreq | None = None
    fan_curve_cpu: list[FanPoint] | None = None
    fan_curve_gpu: list[FanPoint] | None = None

    @model_validator(mode="before")
    @classmethod
    def _toggles(cls, raw: Any) -> Any:
        return _nest_toggles(cls, raw)


class OnPower(Request):
    """The preset put in force on each power source; None for none."""

    ac: str | None = None
    usbc: str | None = None
    battery: str | None = None


class Settings(Request):
    """What the user asked for: the saved profile's settings, or those a
    request gives (a key left out is a setting not given). The profile's
    stores (presets, fan and dock profiles) have routes of their own."""

    native_mode: str | None = None
    cpu_power_system: bool | None = None
    cpu_temp_limit_system: bool | None = None
    gpu_power_system: bool | None = None
    fan_curve_system: bool | None = None
    cpu_freq_system: bool | None = None
    cpu_tools_system: bool | None = None
    gpu_tools_system: bool | None = None
    cpu_power_w: dict[str, int] | None = None
    cpu_temp_offset_c: int | None = None
    gpu_ctgp_offset: int | None = None
    cpu_freq_mhz: CpuFreq | None = None
    fan_curve_cpu: list[FanPoint] | None = None
    fan_curve_gpu: list[FanPoint] | None = None
    cpu_tools: list[ToolUse] | None = None
    gpu_tools: list[ToolUse] | None = None
    fan_boost: bool | None = None
    charge_profile: str | None = None
    charge_threshold: int | None = None
    toggles: dict[str, bool | None] | None = None
    numlock_default: bool | None = None
    capslock_default: bool | None = None
    battery_lighting: str | None = None
    power_saver: str | None = None
    lightbar_mode: str | None = None
    lightbar_color: str | None = None
    lightbar_brightness: int | None = None
    lightbar_speed: int | None = None
    kb_brightness: int | None = None
    preset: str | None = None
    preset_active: dict[str, str | None] | None = None
    preset_on_power: OnPower | None = None
    power_source_seen: str | None = None
    fan_profile: str | None = None
    dock_profile: str | None = None
    monitor_ec_ms: int | None = None
    monitor_kernel_ms: int | None = None
    charge_ema_samples: int | None = None

    @classmethod
    def of(cls, profile: dict, toggles: set[str]) -> Settings:
        """The saved `profile`'s settings: those declared here, and the
        machine's `toggles` it holds. Its stores and keys no setting has
        any more are left out."""
        given = {k: v for k, v in profile.items() if k in cls.model_fields and k != TOGGLES}
        held = {k: profile[k] for k in toggles if k in profile}
        return cls.model_validate({**given, **({TOGGLES: held} if held else {})})

    def engine(self) -> dict:
        """The settings given, as the engine holds them: toggles beside the
        rest, points as lists."""
        out = {k: engine(getattr(self, k)) for k in self.model_fields_set if k != TOGGLES}
        return {**out, **(self.toggles or {})}


class Drift(ApiModel):
    """A setting the hardware doesn't hold as saved."""

    desired: SettingValue
    actual: SettingValue


class Change(ApiModel):
    """A setting written, or that would be (a dry run), and how it went."""

    setting: str
    was: SettingValue
    now: SettingValue
    ok: bool
    error: str = ""


def engine(value: Any) -> Any:
    """`value` as the engine takes it: models to dicts of the fields given,
    fan points to lists."""
    if callable(getattr(value, "engine", None)):
        return value.engine()                  # those with an engine form of their own
    if isinstance(value, ApiModel):
        return {k: engine(getattr(value, k)) for k in value.model_fields_set}
    if isinstance(value, list):
        return [engine(v) for v in value]
    if isinstance(value, dict):
        return {k: engine(v) for k, v in value.items()}
    return value
