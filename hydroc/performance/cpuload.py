# SPDX-License-Identifier: MIT
"""
hydroc.performance.cpuload — how busy the CPU is and how fast it runs.

Load is the share of time not idle across all cores between two readings of
/proc/stat. The clock is the cores' average: cpuinfo_avg_freq where the
kernel has it (what the cores delivered), else scaling_cur_freq (what was
asked for). Both are plain kernel files, the same on every distribution.
"""

from __future__ import annotations

import glob
import os

from hydroc.performance.models import CpuReading

PROC_STAT = "/proc/stat"
CPUFREQ = "/sys/devices/system/cpu/cpu[0-9]*/cpufreq"
FREQ_FILES = ("cpuinfo_avg_freq", "scaling_cur_freq")     # kHz, best first
IDLE_FIELDS = (3, 4)                                       # idle, iowait


def _read(path: str) -> str | None:
    try:
        with open(path) as fh:
            return fh.read().strip()
    except OSError:
        return None


class CpuLoad:
    """Readings of the CPU; load needs the one before, so it's kept here."""

    def __init__(self, stat: str = PROC_STAT, cpufreq: str = CPUFREQ) -> None:
        self._stat = stat
        self._cpufreq = cpufreq
        self._last: tuple[int, int] | None = None

    def read(self) -> CpuReading:
        return CpuReading(cpu_load_pct=self._load(), cpu_mhz=self._mhz())

    def _times(self) -> tuple[int, int] | None:
        """(busy, total) jiffies since boot, all cores."""
        line = (_read(self._stat) or "").splitlines()[:1]
        if not line or not line[0].startswith("cpu "):
            return None
        vals = [int(v) for v in line[0].split()[1:]]
        idle = sum(vals[i] for i in IDLE_FIELDS if i < len(vals))
        return sum(vals) - idle, sum(vals)

    def _load(self) -> float | None:
        now, was = self._times(), self._last
        self._last = now
        if now is None or was is None or now[1] <= was[1]:
            return None
        return round(100 * (now[0] - was[0]) / (now[1] - was[1]), 1)

    def _mhz(self) -> int | None:
        khz = []
        for d in glob.glob(self._cpufreq):
            for f in FREQ_FILES:
                v = _read(os.path.join(d, f))
                if v and v.isdigit():
                    khz.append(int(v))
                    break
        return round(sum(khz) / len(khz) / 1000) if khz else None
