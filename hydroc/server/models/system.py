# SPDX-License-Identifier: MIT
"""
hydroc.server.models.system — the machine as a whole: what it is, its
readings and state, its health, the firmware gate, what runs.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import model_validator

from hydroc.server.models.base import ApiModel, Done, Request, Running
from hydroc.server.models.settings import Change, Drift, SettingValue, Settings, State

SENSORS = "sensors"


class Device(ApiModel):
    """What this runs on, as the firmware says; None where it doesn't."""

    model: str | None = None
    ec_firmware: str | None = None
    bios: str | None = None
    kernel: str


class Firmware(ApiModel):
    """The firmware running, and whether the machine's data was measured on it."""

    status: str
    note: str | None = None
    ec: str | None = None
    bios: str | None = None


class MachineSummary(ApiModel):
    """Who this is, what it can do and from where (a capability's source:
    "config", "driver", "kernel"), and why it can't do the rest."""

    name: str | None = None
    key: str | None = None
    identified: bool
    why: str
    error: str | None = None
    untested: str | None = None      # why its class hasn't been run on one
    capabilities: dict[str, str]
    unavailable: dict[str, str]
    firmware: Firmware | None = None


class ModelSummary(ApiModel):
    """The machine as the page's banners read it."""

    key: str
    name: str | None = None
    features: list[str]
    ec_writes: list[str] | Literal["none"]
    why: str


class ChargeMode(ApiModel):
    id: str
    label: str
    description: str = ""
    limit_pct: int | None = None


class ToggleInfo(ApiModel):
    """An on/off setting the machine has. `excludes`: those the driver
    refuses on at the same time; turning this on turns them off."""

    id: str
    label: str
    description: str = ""
    excludes: list[str]


class Status(ApiModel):
    """What is there: the driver, the readers, the machine."""

    driver_loaded: bool
    hwmon: bool
    battery: bool
    ec_available: bool
    ec_error: str | None = None
    device: Device
    machine: MachineSummary
    model: ModelSummary
    charge_modes: list[ChargeMode]
    toggles: list[ToggleInfo]


class Telemetry(ApiModel):
    """The readings: the kernel's, the EC's (its sensors by the machine's
    ids, with their unit's suffix: cpu_temp_c, fan1_rpm), the battery's and,
    when asked, the GPU's; with what a window follows (the count of presets
    put in force, of fan curve changes, the cooling, the gate). A reading
    not taken yet is absent; one that failed, None."""

    package_w: float | None = None
    cpu_load_pct: float | None = None
    cpu_mhz: int | None = None
    sensors: dict[str, int | float | None] | None = None
    capacity_pct: int | None = None
    charge_now_mah: int | None = None
    charge_full_mah: int | None = None
    charge_full_design_mah: int | None = None
    current_ma: int | None = None
    voltage_mv: int | None = None
    voltage_design_mv: int | None = None
    status: str | None = None
    ac_online: bool | None = None
    volts_per_cell: float | None = None
    coulomb_leg: str | None = None
    coulomb_measured_mah: float | None = None
    coulomb_claimed_mah: int | None = None
    coulomb_ratio: float | None = None
    fabricating: bool | None = None
    gpu_state: str | None = None
    gpu_power_w: float | None = None
    gpu_core_mhz: int | None = None
    gpu_mem_mhz: int | None = None
    gpu_load_pct: int | None = None
    est_charge_mah: float | None = None
    est_rate_ma: float | None = None
    est_samples: int | None = None
    power_source: str | None = None
    preset_seq: int | None = None
    fan_seq: int | None = None
    cooling: str | None = None
    held: bool | None = None

    @model_validator(mode="before")
    @classmethod
    def _sensors(cls, raw: Any) -> Any:
        """The sensors in a map: every key not declared is one."""
        if not isinstance(raw, dict) or SENSORS in raw:
            return raw
        out = {k: v for k, v in raw.items() if k in cls.model_fields}
        sensors = {k: v for k, v in raw.items() if k not in cls.model_fields}
        return {**out, SENSORS: sensors} if sensors else out


class StatInfo(ApiModel):
    """A figure a client can show, as offered."""

    id: str
    group: str
    label: str
    why: str
    needs: str


class StatsCatalog(ApiModel):
    groups: list[str]
    stats: list[StatInfo]


class StatRow(ApiModel):
    """A figure as shown now."""

    id: str
    group: str
    text: str
    label: str
    why: str


class Stats(ApiModel):
    """The figures asked for, the count of presets put in force, and how
    soon to ask again."""

    rows: list[StatRow]
    preset_seq: int
    poll_ms: int


class Interval(ApiModel):
    """How often a source is read, in ms, and the bounds."""

    ms: int
    min_ms: int
    max_ms: int
    default_ms: int


class Monitoring(ApiModel):
    ec: Interval
    kernel: Interval


class MonitoringChoice(Request):
    """How often to read each source, in ms; one left out is unchanged."""

    ec: int | None = None
    kernel: int | None = None


class MonitoringSet(ApiModel):
    ok: bool
    monitoring: Monitoring


class ChargeEstimate(ApiModel):
    """How many of the EC's steps the battery's rate is averaged over."""

    samples: int
    min: int
    max: int
    default: int


class ChargeEstimateChoice(Request):
    samples: int


class ChargeEstimateSet(ApiModel):
    ok: bool
    charge_estimate: ChargeEstimate


class StateReply(ApiModel):
    """The hardware, the saved settings and where from, the drift between
    them (by setting) from one reading; with what is there, the intervals,
    and the page's build (it reloads when that changes)."""

    state: State
    profile: Settings
    profile_source: str
    drift: dict[str, Drift]
    status: Status
    monitoring: Monitoring
    charge_estimate: ChargeEstimate
    ui: str


class Check(ApiModel):
    """One check of the install and the hardware."""

    name: str
    ok: bool
    detail: str
    remedy: str | None = None
    repair: str | None = None
    optional: bool
    unknown: bool
    needs_root: bool


class Health(ApiModel):
    checks: list[Check]
    ok: bool
    failed: int
    repairable: bool


class Repaired(ApiModel):
    """What the repair did: whether it worked, the end of what it printed,
    and the checks after."""

    ok: bool
    output: str
    checks: list[Check]


class Difference(ApiModel):
    """A setting the hardware held otherwise than last asked."""

    setting: str
    intent: SettingValue
    found: SettingValue


class Found(ApiModel):
    """What the hardware held before the boot apply wrote to it; `none`
    when nothing was kept."""

    none: bool | None = None
    when: str | None = None
    reason: str | None = None
    found: State | None = None
    differences: list[Difference] | None = None
    saved_to: str | None = None


class ApplyRun(ApiModel):
    """How an apply the service ran went: why, when (seconds since the
    epoch), and what it changed, or why it failed."""

    reason: str
    at: float
    ok: bool
    error: str | None = None
    changes: list[str] | None = None


class Watch(ApiModel):
    """A state the events hub follows (power source, cooling)."""

    state: str | None = None
    since: float | None = None
    changes: int
    error: str | None = None


class Service(ApiModel):
    """One thing the daemon runs: whether it runs, since when, why not;
    and what some say of themselves (the apply's last run, the dock's
    link, the events hub's counts and watches)."""

    running: bool
    since: float | None = None
    error: str | None = None
    status_error: str | None = None
    last: ApplyRun | None = None
    linked: bool | None = None
    why: str | None = None
    connected: bool | None = None
    address: str | None = None
    uevents: int | None = None
    resumes: int | None = None
    watches: dict[str, Watch] | None = None


class EventsHub(Running):
    """The events hub: the kernel's and logind's, and the states it follows."""

    uevents: int
    resumes: int
    watches: dict[str, Watch]


class Versions(ApiModel):
    """A firmware's parts' versions."""

    ec: str | None = None
    bios: str | None = None


class FirmwareAsk(ApiModel):
    """Firmware the machine's data wasn't measured on, put to the owner."""

    variant: str
    name: str
    running: Versions
    measured: Versions
    note: str


class Gate(ApiModel):
    """Whether the daemon may write: "open", "ask" (with the question) or held."""

    state: str
    why: str
    ask: FirmwareAsk | None = None


class GateAnswer(Request):
    """The owner's answer: "ignore", "ignore_once" or "exit"."""

    choice: str = ""


class GateAnswered(Done):
    state: str | None = None


class Apply(Request):
    """Bring the hardware to `settings`, or to the saved profile; with
    `persist`, saved as the new intent; with `dry_run`, only say what
    would change."""

    settings: Settings | None = None
    persist: bool = False
    dry_run: bool = False


class Applied(ApiModel):
    """What changed, whether all of it took, the state after, and where it
    was saved (or why not)."""

    changes: list[Change]
    ok: bool
    state: State
    persisted: str | None = None
