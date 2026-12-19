# SPDX-License-Identifier: MIT
"""Records of engine.gpu."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GpuReading:
    """The discrete GPU's live figures. `gpu_state` is its runtime PM state
    ("active", "suspended", ...); the figures are None unless it was awake
    and the driver answered."""
    gpu_state: str | None
    gpu_power_w: float | None = None
    gpu_core_mhz: int | None = None
    gpu_mem_mhz: int | None = None
    gpu_load_pct: int | None = None
