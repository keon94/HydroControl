# SPDX-License-Identifier: MIT
"""The performance package's records."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Preset:
    """One of the machine's modes, with the CPU and GPU power, the CPU's
    frequency range and a tool for each of the CPU and GPU on top, and
    the fan and dock profiles that cool it.
    Each is None where the preset leaves it to the system. Built-in
    presets are the modes alone.

    A preset has settings for each cooling the machine can be in (air, and
    a dock's), and this is one of them: (base, id, cooling) is unique."""
    id: str
    label: str
    description: str
    base: str                                       # a mode id
    cpu_power_w: Mapping[str, int] | None = None    # limit id -> watts
    gpu_ctgp_offset: int | None = None
    cpu_freq_mhz: Mapping[str, int] | None = None   # {"min": MHz, "max": MHz}
    cpu_tool: Mapping[str, str] | None = None       # {"name", "args"}; None: none
    gpu_tool: Mapping[str, str] | None = None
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
class CpuReading:
    """The CPU's load and clock over the last sample: load in % of all
    cores busy, clock the average across cores in MHz. None where unread."""
    cpu_load_pct: float | None
    cpu_mhz: int | None
