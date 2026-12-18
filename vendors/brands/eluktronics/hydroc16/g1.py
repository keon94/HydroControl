# SPDX-License-Identifier: MIT
"""The HYDROC-16 G1: Intel, EC project ID 0x19. Measured on one with EC
1.17, which this project no longer has: this class is the old G1 code's
behaviour on today's parts, and hasn't been run on a G1 (README.md, "Machines").

MODES

As Control Center does it: the mode's own fan tables go in first (Office
sets the fan-user bit, which stopped the fans once over empty tables, so a
mode whose tables don't take isn't selected), the CPU's limits are handed
back while the latch still holds them, the latch is cleared, and then the
mode's value is written. The user's fan curves, if they were in force, go
back in after; otherwise the switches are cleared and the stock tables
stay, which Office needs.

FAN BOOST

Bit 6 of `mode`, as on the G2. A mode write clears it; the engine sets it
again after one.

CPU POWER

PL1, PL2 and PL4 in EC registers behind the custom latch
(vendors/chassis/uniwill/cpupower.py). Released, they're zeroed, the latch
is cleared and the mode written again, which puts the firmware's back.

CPU TEMPERATURE LIMIT

The TCC offset byte (vendors/chassis/uniwill/templimit.py), read back from
the CPU where Linux reports it.

GPU POWER

uniwill-laptop's ctgp_offset, which this machine's driver file claims; the
range is config/'s.

GPU MODE

The BIOS's byte in two UEFI variables (vendors/chassis/uniwill/gpumode.py).
"""

from __future__ import annotations

from collections.abc import Callable

from vendors.chassis.uniwill import ec
from vendors.chassis.uniwill.cpupower import EcCpuPower
from vendors.chassis.uniwill.driver import Driver
from vendors.chassis.uniwill.fantables import Curves, FanTableError, FanTables
from vendors.chassis.uniwill.gpumode import BiosGpuMode
from vendors.chassis.uniwill.models import FanTableConfig
from vendors.chassis.uniwill.templimit import EcTempLimit
from vendors.compat import override
from vendors.generic import tcc, uefi
from vendors.models import (CpuPower, CpuTempLimit, FanCurves, FanPoint, GpuModes, GpuPower,
                            Mode)
from vendors.protocols import MachineError, MachineProtocol, variant

_EC_ERRORS = (ec.ECUnavailable, ec.ECWriteRejected)
_FAN_ERRORS = (*_EC_ERRORS, FanTableError)


@variant("eluktronics/hydroc-16/g1-intel-i9_14900hx-nvidia-rtx_4090")
class G1(MachineProtocol):
    CAPABILITIES = frozenset({"modes", "gpu_mode", "fan_boost", "fan_curve", "cpu_power",
                              "cpu_temp_limit", "gpu_power"})

    def __init__(self, data, *, transport: ec.Transport | None = None,
                 variables: uefi.Variables | None = None,
                 applied_tcc: Callable[[], int | None] = tcc.applied_offset):
        super().__init__(data)
        d = data.data
        self.ec = ec.EC(data.chassis, d["registers"], transport)
        self.fans = FanTables(self.ec, FanTableConfig.from_data(d["fan_curve"]))
        self.power = EcCpuPower(self.ec, d["cpu_power"])
        self.temp = EcTempLimit(self.ec, d["cpu_temp_limit"], applied=applied_tcc)
        self.gpu = BiosGpuMode(d["gpu_mode"], variables or uefi.Variables(), machine=self.name)

    def _require_manual(self, what: str) -> None:
        if not self.ec.field("ap_oem", "manual_control"):
            raise MachineError(f"the EC isn't under manual control (uniwill-laptop "
                               f"sets it as it loads), so it would ignore the "
                               f"{what}; nothing was written")

    # -- modes ---------------------------------------------------------------

    def _mode_data(self) -> dict:
        return self.data.data["modes"]

    @override
    def modes(self) -> list[Mode]:
        data = self._mode_data()
        order = self.data.data.get("mode_cycle", list(data))
        return [Mode(k, data[k]["label"], data[k].get("description", "").strip(),
                     data[k].get("icon", ""), tuple(data[k].get("refused_on", ())))
                for k in order]

    @override
    def current_mode(self) -> str | None:
        raw = self.ec.read("mode") & ~self.ec.mask("mode", "fan_boost")
        for name, m in self._mode_data().items():
            if raw == m["value"] or raw in m.get("reads", []):
                return name
        return None

    @override
    def apply_mode(self, mode: str) -> None:
        spec = self._mode_data().get(mode)
        if spec is None:
            raise MachineError(f"{self.name} has no mode {mode!r}; nothing was written")
        stock = self.fans.config.mode_tables.get(mode)
        if stock is None and spec["value"] & self.ec.mask("mode", "fan_user"):
            raise MachineError(f"{spec['label']} stops the fans without tables, and "
                               f"config/ has none for it; nothing was written")
        user = self.fans.current()
        try:
            if stock is not None:
                self.fans.put_stock(stock)
        except _FAN_ERRORS as e:
            raise MachineError(f"{spec['label']}: its fan tables didn't take ({e}), "
                               f"so the mode wasn't selected") from e
        self.power.release()
        try:
            self.ec.write("mode", spec["value"])
        except _EC_ERRORS as e:
            raise MachineError(f"{spec['label']}: {e}") from e
        self._restore_fans(user)

    def _restore_fans(self, user: Curves | None) -> None:
        """The user's curves back over the mode's, or the switches cleared."""
        try:
            if user is not None:
                self.fans.put(user)
            elif self.fans.in_force():
                self.fans.release(keep_latch=False)
        except _FAN_ERRORS as e:
            raise MachineError(f"the mode took, but the fans didn't follow: {e}") from e

    # -- fan boost -------------------------------------------------------------

    @override
    def fan_boost(self) -> bool | None:
        return bool(self.ec.read("mode") & self.ec.mask("mode", "fan_boost"))

    @override
    def set_fan_boost(self, on: bool) -> None:
        bit = self.ec.mask("mode", "fan_boost")
        raw = self.ec.read("mode")
        if bool(raw & bit) == on:
            return
        try:
            self.ec.write("mode", raw | bit if on else raw & ~bit)
        except _EC_ERRORS as e:
            raise MachineError(f"fan boost: {e}") from e

    # -- fan curves --------------------------------------------------------------

    @override
    def fan_curves(self) -> FanCurves:
        return self.fans.spec()

    @override
    def current_fan_curves(self) -> dict[str, tuple[FanPoint, ...]] | None:
        return self.fans.current()

    @override
    def set_fan_curves(self, curves: Curves) -> None:
        self._require_manual("tables")
        try:
            self.fans.put(curves)
        except _FAN_ERRORS as e:
            raise MachineError(f"fan curves: {e}. Hand the fans back to the "
                               f"system to clear what was written") from e

    @override
    def release_fan_curves(self) -> None:
        try:
            self.fans.release(keep_latch=False)
        except _FAN_ERRORS as e:
            raise MachineError(f"fan curves: {e}. A power cycle clears it") from e

    # -- CPU power ---------------------------------------------------------------

    @override
    def cpu_power(self) -> CpuPower:
        return self.power.spec()

    @override
    def current_cpu_power(self) -> dict[str, int] | None:
        return self.power.current()

    @override
    def set_cpu_power(self, watts: dict[str, int]) -> None:
        self._require_manual("limits")
        self.power.set(watts)

    @override
    def release_cpu_power(self) -> None:
        """The registers zeroed and the latch cleared, then the mode byte
        written again as it reads, boost and all, for the firmware to put
        its own limits back."""
        self.power.release()
        try:
            self.ec.write("mode", self.ec.read("mode"))
        except _EC_ERRORS as e:
            raise MachineError(f"CPU power: {e}. Select a mode to hand the "
                               f"CPU's limits back") from e

    # -- CPU temperature limit ---------------------------------------------------

    @override
    def cpu_temp_limit(self) -> CpuTempLimit:
        return self.temp.spec()

    @override
    def current_cpu_temp_limit(self) -> int | None:
        return self.temp.current()

    @override
    def set_cpu_temp_limit(self, offset_c: int) -> None:
        self._require_manual("offset")
        self.temp.set(offset_c)

    @override
    def release_cpu_temp_limit(self) -> None:
        self.temp.release()

    # -- GPU power (the driver's ctgp_offset) --------------------------------------

    def _driver(self) -> Driver:
        d = self.data.driver
        if not isinstance(d, Driver) or not d.bound():
            raise MachineError("the GPU's power is set through uniwill-laptop, "
                               "which isn't bound; nothing was written")
        return d

    @override
    def gpu_power(self) -> GpuPower:
        d = self.data.data["gpu_power"]
        return GpuPower(d["min_w"], d["max_w"], d.get("base_w"), d.get("note", "").strip())

    @override
    def current_gpu_power(self) -> int | None:
        d = self.data.driver
        return (d.ctgp_offset() or None) if isinstance(d, Driver) else None

    @override
    def set_gpu_power(self, offset_w: int) -> None:
        spec = self.gpu_power()
        if not isinstance(offset_w, int) or not spec.min_w <= offset_w <= spec.max_w:
            raise MachineError(f"GPU offset {offset_w!r} W is outside "
                               f"{spec.min_w}..{spec.max_w} W; nothing was written")
        self._driver().set_ctgp_offset(offset_w)

    @override
    def release_gpu_power(self) -> None:
        if self.current_gpu_power():
            self._driver().set_ctgp_offset(0)

    # -- GPU mode --------------------------------------------------------------

    @override
    def gpu_modes(self) -> GpuModes:
        return self.gpu.modes()

    @override
    def current_gpu_mode(self) -> str | None:
        return self.gpu.current()

    @override
    def set_gpu_mode(self, mode: str) -> bool:
        return self.gpu.set(mode)
