# SPDX-License-Identifier: MIT
"""The CPU's frequency range, through the kernel's cpufreq policies.

Every Linux CPU driver (amd-pstate, intel_pstate, acpi-cpufreq) exposes the
same files under /sys/devices/system/cpu/cpufreq/policy<N>, in kHz:

    cpuinfo_min_freq   the lowest the hardware runs at
    cpuinfo_max_freq   the highest it boosts to
    scaling_min_freq   the floor the kernel holds the policy's cores to
    scaling_max_freq   the ceiling

so the range is the same capability on every machine, set the same way. The
kernel clamps a write to the policy's own cpuinfo range: on a CPU whose
cores top out at different clocks, one ceiling for all lands each core at
the lower of the two. The scaling files are root-only to write and go back
to the whole range at every boot.
"""

from __future__ import annotations

import glob
import os
from collections.abc import Mapping

from vendors.compat import override
from vendors.models import CpuFreqRange
from vendors.protocols import KernelAdapter, MachineError

POLICIES = "sys/devices/system/cpu/cpufreq"
CAPABILITY = "cpu_freq"
KHZ = 1000


class CpuFreq(KernelAdapter):
    """cpu_freq on every cpufreq policy at once. Values are MHz; the files
    hold kHz."""

    CAPABILITIES = frozenset({CAPABILITY})

    def __init__(self, root: str = "/") -> None:
        self._dir = os.path.join(root, POLICIES)

    def _policies(self) -> list[str]:
        return sorted(d for d in glob.glob(os.path.join(self._dir, "policy[0-9]*"))
                      if os.path.isfile(os.path.join(d, "scaling_max_freq")))

    @staticmethod
    def _mhz(policy: str, name: str) -> int:
        """A frequency file of `policy`, in MHz. MachineError if unreadable."""
        try:
            with open(os.path.join(policy, name)) as fh:
                return round(int(fh.read().strip()) / KHZ)
        except (OSError, ValueError) as e:
            raise MachineError(f"cpufreq: can't read {name}: {e}") from None

    @staticmethod
    def _write(policy: str, name: str, mhz: int) -> None:
        try:
            with open(os.path.join(policy, name), "w") as fh:
                fh.write(str(mhz * KHZ))
        except OSError as e:
            raise MachineError(f"cpufreq: {os.path.basename(policy)}/{name} "
                               f"refused {mhz} MHz: {e}") from None

    @override
    def offers(self, capability: str) -> bool:
        return capability == CAPABILITY and bool(self._policies())

    @override
    def why_not(self, capability: str) -> str:
        if capability == CAPABILITY:
            return "the kernel has no cpufreq driver for this CPU"
        return super().why_not(capability)

    @override
    def cpu_freq(self) -> CpuFreqRange:
        ps = self._policies()
        if not ps:
            raise self._unsupported(CAPABILITY)
        return CpuFreqRange(min(self._mhz(p, "cpuinfo_min_freq") for p in ps),
                            max(self._mhz(p, "cpuinfo_max_freq") for p in ps))

    @override
    def current_cpu_freq(self) -> dict[str, int] | None:
        """The widest range any core is held to: the lowest floor and the
        highest ceiling. A core clamped below a ceiling it can't reach
        doesn't count against it."""
        ps = self._policies()
        if not ps:
            return None
        return {"min": min(self._mhz(p, "scaling_min_freq") for p in ps),
                "max": max(self._mhz(p, "scaling_max_freq") for p in ps)}

    def _checked(self, mhz: Mapping[str, int]) -> tuple[int, int]:
        """(min, max) from `mhz`, inside the hardware's range and in order."""
        try:
            lo, hi = int(mhz["min"]), int(mhz["max"])
        except (KeyError, TypeError, ValueError):
            raise MachineError('cpufreq: expected {"min": MHz, "max": MHz}') from None
        r = self.cpu_freq()
        if not r.min_mhz <= lo <= hi <= r.max_mhz:
            raise MachineError(f"cpufreq: {lo}-{hi} MHz needs a floor no higher than "
                               f"its ceiling, both within {r.min_mhz}-{r.max_mhz} MHz; "
                               "nothing was written")
        return lo, hi

    @override
    def set_cpu_freq(self, mhz: Mapping[str, int]) -> None:
        """Each policy opened to its whole range first, then held to the new
        one, so neither bound ever crosses the other on the way."""
        lo, hi = self._checked(mhz)
        for p in self._policies():
            self._write(p, "scaling_min_freq", self._mhz(p, "cpuinfo_min_freq"))
            self._write(p, "scaling_max_freq", hi)
            self._write(p, "scaling_min_freq", lo)

    @override
    def release_cpu_freq(self) -> None:
        for p in self._policies():
            self._write(p, "scaling_max_freq", self._mhz(p, "cpuinfo_max_freq"))
            self._write(p, "scaling_min_freq", self._mhz(p, "cpuinfo_min_freq"))
