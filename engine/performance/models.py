# SPDX-License-Identifier: MIT
"""The performance package's records."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from engine.core.models import Change


@dataclass(frozen=True)
class Preset:
    """One of the machine's modes, with the CPU and GPU power, the CPU's
    temperature limit and frequency range, and tools for each of the CPU and GPU on top, and
    the fan and dock profiles that cool it.
    Each is None where the preset leaves it to the system. Built-in
    presets are the modes, with the CPU limits config/ gives each.

    A preset has settings for each cooling the machine can be in (air, and
    a dock's), and this is one of them: (base, id, cooling) is unique."""
    id: str
    label: str
    description: str
    base: str                                       # a mode id
    cpu_power_w: Mapping[str, int] | None = None    # limit id -> watts
    cpu_temp_offset_c: int | None = None            # °C below TjMax
    gpu_ctgp_offset: int | None = None
    cpu_freq_mhz: Mapping[str, int] | None = None   # {"min": MHz, "max": MHz}
    cpu_tools: list[Mapping[str, str]] | None = None  # each {"name", "args"}; None: none
    gpu_tools: list[Mapping[str, str]] | None = None
    fan_profile: str | None = None                  # this cooling's; None: the system's
    dock_profile: str | None = None                 # a dock cooling's; None: the system's
    builtin: bool = False
    icon: str = ""                                  # the mode's, for a built-in
    cooling: str = "air"                            # which of its settings these are

    @property
    def name(self) -> str:
        """What it's called wherever it's shown: the icon, then the label."""
        return f"{self.icon} {self.label}" if self.icon else self.label


@dataclass(frozen=True)
class Tool:
    """A program a preset may run for the CPU or GPU (config/app.yaml):
    the first of `paths` that exists, with `args` before the preset's own."""
    name: str
    paths: tuple[str, ...]
    args: tuple[str, ...] = ()


@dataclass(frozen=True)
class ToolRun:
    """One run of a preset's tool (engine.performance.tools): what ran,
    and whether it worked. `error` is one line, for the log and a
    notification; `said` the whole of what went wrong, for the app: the
    exit status and the last lines the program wrote."""
    key: str                    # "gpu_tools"
    name: str
    args: str
    ok: bool = True
    error: str = ""
    said: str = ""

    def change(self) -> Change:
        """The run as an apply reports each setting."""
        return Change(self.key, None, f"{self.name} {self.args}".strip(),
                      ok=self.ok, error=self.error)


@dataclass(frozen=True)
class CpuReading:
    """The CPU's load and clock over the last sample: load in % of all
    cores busy, clock the average across cores in MHz. None where unread."""
    cpu_load_pct: float | None
    cpu_mhz: int | None
