# SPDX-License-Identifier: MIT
"""The CPU's power limits as EC registers behind a latch: a variant's
`cpu_power:` block with `via: ec` (config/schema/core.yaml).

The EC takes the watts only while the latch's bit is set, and only after
it's been set fresh: the latch is cleared, then set (as Control Center and
tuxedo-drivers do), then the watts are written. 0 in a register is the
mode's own limit. A register whose `half_scale` field is set holds half the
watts, so it's set in steps of 2.

Released, the registers go back to 0 and the latch is cleared. What else
the firmware needs to take its own limits back (on the G1, the mode
written again) is the machine's.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping

from vendors.chassis.uniwill import ec as ec_mod
from vendors.models import CpuPower, PowerLimit
from vendors.protocols import MachineError

_EC_ERRORS = (ec_mod.ECUnavailable, ec_mod.ECWriteRejected)


class EcCpuPower:
    """One variant's CPU limits, on its EC."""

    ARM_S = 0.05                     # between clearing the latch and setting it

    def __init__(self, ec: ec_mod.EC, data: Mapping, *,
                 sleep: Callable[[float], None] = time.sleep):
        self.ec = ec
        self.data = data
        self.route = data["ec"]
        self._sleep = sleep

    def _latch(self) -> tuple[str, int]:
        latch = self.route["latch"]
        return latch["register"], self.ec.mask(latch["register"], latch["field"])

    def armed(self) -> bool:
        """The latch is set: the EC holds the registers' watts."""
        reg, bit = self._latch()
        return bool(self.ec.read(reg) & bit)

    def _scale(self, lid: str) -> int:
        """2 where the limit's register is at half scale now, else 1."""
        half = self.route["registers"][lid].get("half_scale")
        if half is None:
            return 1
        return 2 if self.ec.field(half["register"], half["field"]) else 1

    def spec(self) -> CpuPower:
        limits = []
        for lid, v in self.data["limits"].items():
            try:
                step = self._scale(lid)
            except _EC_ERRORS:
                step = 1
            limits.append(PowerLimit(lid, v["label"], v["min_w"], v["max_w"],
                                     v.get("description", "").strip(), step_w=step))
        return CpuPower(limits=tuple(limits), readable=True,
                        note=self.data.get("note", "").strip())

    def current(self) -> dict[str, int] | None:
        """The limits the EC holds, in watts; None while the mode's own are
        in force (the latch clear, or every register 0)."""
        if not self.armed():
            return None
        out = {}
        for lid, r in self.route["registers"].items():
            raw = self.ec.read(r["register"])
            if raw:
                out[lid] = raw * self._scale(lid)
        return out or None

    def _check(self, watts: Mapping[str, int]) -> None:
        """MachineError for a limit unknown, out of range, off its step, or
        below one before it in config/'s order (sustained, short, peak)."""
        limits = self.data["limits"]
        for lid, w in watts.items():
            if lid not in limits:
                raise MachineError(f"no CPU limit {lid!r}; nothing was written")
            lim = limits[lid]
            if not isinstance(w, int) or not lim["min_w"] <= w <= lim["max_w"]:
                raise MachineError(f"{lim['label']} {w!r} W is outside "
                                   f"{lim['min_w']}..{lim['max_w']} W; nothing was written")
            if w % self._scale(lid):
                raise MachineError(f"{lim['label']} is set in steps of 2 W here, "
                                   f"not {w} W; nothing was written")
        given = [lid for lid in limits if lid in watts]
        for lo, hi in zip(given, given[1:]):
            if watts[hi] < watts[lo]:
                raise MachineError(f"{limits[hi]['label']} ({watts[hi]} W) is below "
                                   f"{limits[lo]['label']} ({watts[lo]} W); nothing was written")

    def set(self, watts: Mapping[str, int]) -> None:
        """Arm the latch afresh, then write the watts named. MachineError if
        one is refused or the EC doesn't take it."""
        self._check(watts)
        reg, bit = self._latch()
        try:
            cur = self.ec.read(reg)
            self.ec.write(reg, cur & ~bit)
            self._sleep(self.ARM_S)
            self.ec.write(reg, cur | bit)
            for lid in self.data["limits"]:         # config/'s order
                if lid in watts:
                    self.ec.write(self.route["registers"][lid]["register"],
                                  watts[lid] // self._scale(lid))
        except _EC_ERRORS as e:
            raise MachineError(f"CPU power: {e}. Hand the CPU back to the "
                               f"system to clear what was written") from e

    def release(self) -> None:
        """Every register back to 0, then the latch cleared."""
        reg, bit = self._latch()
        try:
            for r in self.route["registers"].values():
                if self.ec.read(r["register"]):
                    self.ec.write(r["register"], 0)
            cur = self.ec.read(reg)
            if cur & bit:
                self.ec.write(reg, cur & ~bit)
        except _EC_ERRORS as e:
            raise MachineError(f"CPU power: {e}. A power cycle clears it") from e
