# SPDX-License-Identifier: MIT
"""
hydroc.server.models.performance — presets, the machine's own modes, CPU
and GPU power, the CPU's temperature limit, and the GPU's mode (the MUX).
"""

from __future__ import annotations

from typing import Literal

from hydroc.server.models.base import ApiModel, Request
from hydroc.server.models.settings import Change, CpuFreq, OnPower, State, ToolUse

# -- presets ------------------------------------------------------------------


class PresetSettings(Request):
    """What a preset sets on top of its mode, for one cooling; each None
    where it leaves it to the system. CPU power by the machine's limit ids."""

    cpu_power_w: dict[str, int] | None = None
    cpu_temp_offset_c: int | None = None
    gpu_ctgp_offset: int | None = None
    cpu_freq_mhz: CpuFreq | None = None
    cpu_tools: list[ToolUse] | None = None
    gpu_tools: list[ToolUse] | None = None
    fan_profile: str | None = None
    dock_profile: str | None = None


class PresetVariant(PresetSettings):
    """A preset's settings in one cooling, and how they read."""

    desc: str


class PresetInfo(PresetSettings):
    """A preset as listed: its settings in the cooling in force at the top,
    and in each cooling, by id, under `cooling`."""

    id: str
    name: str
    label: str
    icon: str
    desc: str
    active: bool
    builtin: bool
    base: str
    base_name: str | None = None
    cooling: dict[str, PresetVariant]


class Cooling(ApiModel):
    id: str
    label: str
    icon: str
    name: str


class Coolings(ApiModel):
    """The cooling in force and those the machine can be in."""

    now: str
    kinds: list[Cooling]


class Current(PresetSettings):
    """What's in force, as a preset: the base a new one starts from."""

    base: str | None = None


class NativeMode(ApiModel):
    """One of the machine's own modes, the power sources it's refused on,
    and the CPU limits its built-in preset holds (None: the firmware's)."""

    id: str
    name: str
    label: str
    icon: str
    desc: str
    refused_on: list[str]
    cpu_power_w: dict[str, int] | None = None


class Button(ApiModel):
    """The machine's profile button: whether it's heard, and how often pressed."""

    listening: bool
    device: str | None = None
    error: str | None = None
    presses: int


class Presets(ApiModel):
    """What every reply about presets carries: the one in force, the list,
    and the one for each power source."""

    applied: str | None = None
    presets: list[PresetInfo]
    on_power: OnPower


class PresetListing(Presets):
    """GET /api/presets: with the coolings, what's in force, the tools
    each part (cpu, gpu) can run, the machine's own modes and the one in
    force, the power source, and the profile button."""

    cooling: Coolings
    current: Current
    tools: dict[str, list[str]]
    native: list[NativeMode]
    native_active: str | None = None
    power_now: str | None = None
    button: Button


class ToolRun(ApiModel):
    """How a tool last went, with what it said."""

    name: str
    args: str
    ok: bool
    said: str


class ToolRuns(ApiModel):
    ok: bool
    runs: dict[str, list[ToolRun]]


class PresetChoice(Request):
    preset: str
    via: Literal["app", "tray"] = "app"       # where it was chosen, for the log


class PresetApplied(Presets):
    """A preset put in force: whether all of it took, in which cooling, what
    changed and the state after."""

    ok: bool
    preset: str
    cooling: str
    changes: list[Change]
    state: State


class PresetSave(PresetSettings):
    """A preset saved: `id` to update one, else a new one named `name`.
    With `base`, these settings; without, what's in force. `variants`:
    settings for some coolings, by id; else for `cooling` if named."""

    id: str | None = None
    name: str | None = None
    base: str | None = None
    cooling: str | None = None
    variants: dict[str, PresetSettings] | None = None


class PresetRename(Request):
    id: str
    name: str


class PresetId(Request):
    id: str


class PresetOnPower(Request):
    """The preset put in force on changing to `source`; None for none."""

    source: str
    id: str | None = None


class PresetEdited(Presets):
    ok: bool
    id: str | None = None


# -- the machine's own modes --------------------------------------------------


class NativeChoice(Request):
    """Hand the machine to the EC in `mode`; `boost`, if given, with it."""

    mode: str
    boost: bool | None = None


class NativeApplied(ApiModel):
    ok: bool
    native_mode: str
    active: str | None = None
    boost: bool | None = None
    changes: list[Change]
    state: State


# -- CPU and GPU power ----------------------------------------------------------


class PowerLimit(ApiModel):
    """One of the CPU's power limits, by the machine's id."""

    id: str
    label: str
    min_w: int
    max_w: int
    description: str
    step_w: int = 1


class CpuPowerSpec(ApiModel):
    limits: list[PowerLimit]
    readable: bool
    note: str = ""


class CpuTempLimitSpec(ApiModel):
    """How far below its maximum (TjMax) the CPU may be made to slow
    itself, in °C; the label and description are the machine's."""

    label: str
    description: str
    min_c: int
    max_c: int
    note: str = ""


class GpuPowerSpec(ApiModel):
    """The GPU's power offset on its base; the base where it was read."""

    min_w: int
    max_w: int
    base_w: int | None = None
    note: str = ""


class CpuFreqSpec(ApiModel):
    min_mhz: int
    max_mhz: int


class PowerGroup(ApiModel):
    """Whether the machine has a group, why not, and whether the profile
    leaves it to the system."""

    supported: bool
    why: str | None = None
    system: bool


class CpuPower(PowerGroup):
    spec: CpuPowerSpec | None = None


class CpuTempLimit(PowerGroup):
    spec: CpuTempLimitSpec | None = None


class GpuPower(PowerGroup):
    spec: GpuPowerSpec | None = None


class CpuFreqGroup(PowerGroup):
    spec: CpuFreqSpec | None = None


class Power(ApiModel):
    cpu_power: CpuPower
    cpu_temp_limit: CpuTempLimit
    gpu_power: GpuPower
    cpu_freq: CpuFreqGroup


# -- the GPU's mode -------------------------------------------------------------


class Risk(ApiModel):
    """Something found that may leave the machine without a desktop in a mode."""

    name: str
    detail: str
    remedy: str


class GpuModeInfo(ApiModel):
    """A mode the firmware can boot in, and what may go wrong in it."""

    id: str
    label: str
    note: str
    risks: list[Risk]


class Gpu(ApiModel):
    """The GPU's mode, as stored for boot; the GPUs present, and how to
    get back if a mode leaves no desktop. Absent where the machine has none."""

    supported: bool
    error: str | None = None
    writable: bool | None = None
    igpu_present: bool | None = None
    dgpu_present: bool | None = None
    recovery: str | None = None
    modes: list[GpuModeInfo] | None = None
    mode: str | None = None
    label: str | None = None
    note: str | None = None
    panel_gpu: str | None = None
    reboot_pending: bool | None = None


class GpuChoice(Request):
    """The mode to boot in next; `confirm`, as this writes non-volatile
    firmware; `acknowledge_risks`, past what preflight found."""

    mode: str
    confirm: bool = False
    acknowledge_risks: bool = False


class GpuModeSet(ApiModel):
    ok: bool
    changed: bool
    mode: str
    was: str | None = None
    message: str
    recovery: str | None = None
