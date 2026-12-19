# SPDX-License-Identifier: MIT
"""
engine.gpu.readings — the discrete GPU's power, clocks and load.

The driver is asked (nvidia-smi) only while runtime PM has the GPU awake: a
driver client wakes a sleeping GPU, and keeping it from sleep costs watts on
battery. Asleep, the reading says so and carries no figures. The server
asks only while a page shows a GPU graph.
"""

from __future__ import annotations

import logging
import shutil
import subprocess

from engine.gpu import device
from engine.gpu.models import GpuReading

log = logging.getLogger("openchassis.gpu")

AWAKE = "active"
SMI = "nvidia-smi"
QUERY = "power.draw,clocks.gr,clocks.mem,utilization.gpu"
TIMEOUT_S = 2


def _num(v: str) -> float | None:
    try:
        return float(v)
    except ValueError:                     # "[N/A]", "[Not Supported]"
        return None


def _whole(v: float | None) -> int | None:
    return None if v is None else round(v)


class GpuReadings:
    """Reads the GPU found at start, if any, through nvidia-smi."""

    def __init__(self, dgpu: str | None = None, run=subprocess.run,
                 which=shutil.which) -> None:
        self._dgpu = dgpu
        self._run = run
        self._smi = which(SMI)

    def read(self) -> GpuReading:
        state = device.rtx_state(self._dgpu)
        if state != AWAKE or not self._smi:
            return GpuReading(gpu_state=state)
        vals = self._query()
        if vals is None:
            return GpuReading(gpu_state=state)
        power, core, mem, load = (_num(v) for v in vals)
        return GpuReading(gpu_state=state,
                          gpu_power_w=None if power is None else round(power, 1),
                          gpu_core_mhz=_whole(core), gpu_mem_mhz=_whole(mem),
                          gpu_load_pct=_whole(load))

    def _query(self) -> list[str] | None:
        try:
            r = self._run([self._smi, f"--query-gpu={QUERY}",
                           "--format=csv,noheader,nounits"],
                          capture_output=True, text=True, timeout=TIMEOUT_S)
        except (OSError, subprocess.TimeoutExpired) as e:
            log.debug("nvidia-smi: %s", e)
            return None
        lines = r.stdout.strip().splitlines() if r.returncode == 0 else []
        vals = [v.strip() for v in lines[0].split(",")] if lines else []
        return vals if len(vals) == 4 else None
