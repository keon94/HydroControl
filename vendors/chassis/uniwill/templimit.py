# SPDX-License-Identifier: MIT
"""How far below its maximum (TjMax) the CPU slows itself, as one EC byte:
a variant's `cpu_temp_limit:` block with `via: ec` (config/schema/core.yaml).

The byte holds the offset and an enable bit; 0 hands the limit back to the
firmware. The EC passes the byte to the CPU only when it changes, so the
offset the CPU holds can fall behind it (a boot puts the mode's own back in
the CPU, and the EC still reads the old byte). Where Linux reports the
offset in force (vendors/generic/tcc.py), that is what's read, and a byte
already written is written 0 first so the EC sends it again.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

from vendors.chassis.uniwill import ec as ec_mod
from vendors.models import CpuTempLimit
from vendors.protocols import MachineError

_EC_ERRORS = (ec_mod.ECUnavailable, ec_mod.ECWriteRejected)


class EcTempLimit:
    """One variant's throttle offset, on its EC. `applied`: the offset the
    CPU holds now, or None where that can't be read."""

    def __init__(self, ec: ec_mod.EC, data: Mapping, *,
                 applied: Callable[[], int | None]):
        self.ec = ec
        self.data = data
        self.route = data["ec"]
        self._applied = applied

    def _masks(self) -> tuple[str, int, int]:
        """The register, its offset field's mask and its enable bit's."""
        reg = self.route["register"]
        return reg, self.ec.mask(reg, self.route["offset"]), self.ec.mask(reg, self.route["enable"])

    def _byte(self, offset_c: int) -> int:
        reg, offset, enable = self._masks()
        shift = (offset & -offset).bit_length() - 1
        return enable | (offset_c << shift) & offset

    def spec(self) -> CpuTempLimit:
        d = self.data
        return CpuTempLimit(d["label"], d.get("description", "").strip(), d["min_c"],
                            d["max_c"], d.get("note", "").strip())

    def current(self) -> int | None:
        """The offset in force, or None while the byte hands it to the firmware."""
        reg, offset, enable = self._masks()
        raw = self.ec.read(reg)
        if not raw & enable:
            return None
        applied = self._applied()
        if applied is not None:
            return applied
        return (raw & offset) >> ((offset & -offset).bit_length() - 1)

    def set(self, offset_c: int) -> None:
        lo, hi = self.data["min_c"], self.data["max_c"]
        if not isinstance(offset_c, int) or not lo <= offset_c <= hi:
            raise MachineError(f"{self.data['label']} {offset_c!r} °C is outside "
                               f"{lo}..{hi} °C; nothing was written")
        reg = self.route["register"]
        want = self._byte(offset_c)
        try:
            if self.ec.read(reg) == want and self._applied() not in (None, offset_c):
                self.ec.write(reg, 0)          # the EC sends only a change
            self.ec.write(reg, want)
        except _EC_ERRORS as e:
            raise MachineError(f"{self.data['label']}: {e}") from e

    def release(self) -> None:
        reg = self.route["register"]
        try:
            if self.ec.read(reg):
                self.ec.write(reg, 0)
        except _EC_ERRORS as e:
            raise MachineError(f"{self.data['label']}: {e}") from e
