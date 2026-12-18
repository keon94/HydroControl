# SPDX-License-Identifier: MIT
"""Machines with one capability each, and nothing behind it.

For engine tests that are about what the engine does with a capability, not
about any machine: the modes are three made-up ones and the GPU mode is a
name in memory, each "written" by recording it. tests/machines/fake_machine.py is the other kind, a whole G2 faked at
the operating system's edge.
"""

from __future__ import annotations

from vendors.compat import override
from dataclasses import replace

from vendors.models import (CpuPower, CpuTempLimit, Detected, FanCurves, FanPoint, GpuMode, GpuModes,
                            GpuPower, Mode, PowerLimit, VariantData)
from vendors.protocols import MachineError, MachineProtocol

MODES = [Mode("fast", "Fast", "all of it", icon="⚡"), Mode("even", "Even"),
         Mode("quiet", "Quiet", "as little as it can")]


class StubMachine(MachineProtocol):
    """Has "modes" unless told otherwise; set `fail` to make apply_mode
    refuse."""

    CAPABILITIES = frozenset({"modes"})
    KEY = "stub/machine/one"

    def __init__(self, mode: str | None = "even"):
        super().__init__(VariantData(self.KEY, "Stub Machine", {}, {}))
        self.mode = mode
        self.applied: list[str] = []
        self.fail: str | None = None

    @override
    def modes(self) -> list[Mode]:
        return list(MODES)

    @override
    def current_mode(self) -> str | None:
        return self.mode

    @override
    def apply_mode(self, mode: str) -> None:
        if self.fail:
            raise MachineError(self.fail)
        if mode not in {m.id for m in MODES}:
            raise MachineError(f"no mode {mode!r}")
        self.applied.append(mode)
        self.mode = mode


class NoModes(MachineProtocol):
    """Identified, and without a single capability."""

    KEY = "stub/machine/none"

    def __init__(self):
        super().__init__(VariantData(self.KEY, "Bare Machine", {}, {}))


def detected(machine: MachineProtocol) -> Detected:
    return Detected(machine, None, "pinned by a test")


GPU = (GpuMode("dynamic", "Dynamic", "both", True, "amd"),
       GpuMode("dgpu", "dGPU only", "the RTX", True, "nvidia"),
       GpuMode("igpu", "iGPU only", "the Radeon", True, "amd"))


class StubGpu(MachineProtocol):
    """A firmware GPU mode held in memory. `stored` is the mode the firmware
    has (None: a byte no mode has); `broken` makes reading it raise, the way
    disagreeing variables do; `writable` limits what set_gpu_mode takes."""

    CAPABILITIES = frozenset({"gpu_mode"})
    KEY = "stub/machine/gpu"

    def __init__(self, stored: str | None = "dynamic",
                 writable=("dynamic", "dgpu", "igpu")):
        super().__init__(VariantData(self.KEY, "Stub GPU Machine", {}, {}))
        self.stored = stored
        self.writable = frozenset(writable)
        self.broken: str | None = None
        self.writes: list[str] = []

    @override
    def gpu_modes(self) -> GpuModes:
        return GpuModes(tuple(replace(g, writable=g.id in self.writable) for g in GPU),
                        recovery="set it back in the BIOS", igpu_vendor="amd")

    @override
    def current_gpu_mode(self) -> str | None:
        if self.broken:
            raise MachineError(self.broken)
        return self.stored

    @override
    def set_gpu_mode(self, mode: str) -> bool:
        if mode not in self.writable:
            raise MachineError(f"{mode} is not offered; nothing was written")
        if self.current_gpu_mode() == mode:
            return False
        self.writes.append(mode)
        self.stored = mode
        return True


CPU_LIMITS = (PowerLimit("sustained", "Sustained", 15, 120),
              PowerLimit("short", "Short", 15, 150))
CURVE = ((0, 0, 0), (45, 40, 30), (60, 55, 50), (75, 70, 80), (90, 85, 100))


class StubPower(StubMachine):
    """Modes, plus fan boost and the three groups, held in memory. A group
    in None is the firmware's. `readable` says whether the CPU limits read
    back; `fail` (from StubMachine) makes every write refuse. `log` is each
    write and release, in order."""

    CAPABILITIES = frozenset({"modes", "fan_boost", "cpu_power", "gpu_power", "fan_curve"})
    KEY = "stub/machine/power"

    def __init__(self, readable: bool = True):
        super().__init__()
        self.readable = readable
        self.boost: bool | None = False
        self.cpu: dict[str, int] | None = None
        self.gpu: int | None = None
        self.curves: dict | None = None
        self.log: list[tuple] = []

    def _do(self, *entry):
        if self.fail:
            raise MachineError(self.fail)
        self.log.append(entry)

    @override
    def apply_mode(self, mode: str) -> None:
        super().apply_mode(mode)
        self.log.append(("mode", mode))
        self.boost, self.cpu = False, None       # what a mode resets, here

    @override
    def fan_boost(self) -> bool | None:
        return self.boost

    @override
    def set_fan_boost(self, on: bool) -> None:
        self._do("boost", on)
        self.boost = on

    @override
    def cpu_power(self) -> CpuPower:
        return CpuPower(CPU_LIMITS, self.readable)

    @override
    def current_cpu_power(self) -> dict[str, int] | None:
        return dict(self.cpu) if self.readable and self.cpu else None

    @override
    def set_cpu_power(self, watts: dict[str, int]) -> None:
        self._do("cpu", dict(watts))
        self.cpu = {**(self.cpu or {}), **watts}

    @override
    def release_cpu_power(self) -> None:
        self._do("release cpu")
        self.cpu = None

    @override
    def gpu_power(self) -> GpuPower:
        return GpuPower(0, 25, 95)

    @override
    def current_gpu_power(self) -> int | None:
        return self.gpu

    @override
    def set_gpu_power(self, offset_w: int) -> None:
        self._do("gpu", offset_w)
        self.gpu = offset_w

    @override
    def release_gpu_power(self) -> None:
        self._do("release gpu")
        self.gpu = None

    @override
    def fan_curves(self) -> FanCurves:
        pts = tuple(FanPoint(*p) for p in CURVE)
        return FanCurves(("cpu", "gpu"), 3, 11, 25, 100,
                         presets={"quiet": {"cpu": pts, "gpu": pts}})

    @override
    def current_fan_curves(self) -> dict | None:
        return self.curves

    @override
    def set_fan_curves(self, curves: dict) -> None:
        self._do("curves", {f: tuple(c) for f, c in curves.items()})
        self.curves = dict(curves)

    @override
    def release_fan_curves(self) -> None:
        self._do("release curves")
        self.curves = None


TEMP = CpuTempLimit("Throttle offset", "Slows the CPU this far below its maximum.", 1, 63)


class StubTemp(StubPower):
    """StubPower, plus the CPU's temperature limit in memory (`temp`, None
    while it's the firmware's)."""

    CAPABILITIES = StubPower.CAPABILITIES | {"cpu_temp_limit"}
    KEY = "stub/machine/temp"

    def __init__(self):
        super().__init__()
        self.temp: int | None = None

    @override
    def cpu_temp_limit(self) -> CpuTempLimit:
        return TEMP

    @override
    def current_cpu_temp_limit(self) -> int | None:
        return self.temp

    @override
    def set_cpu_temp_limit(self, offset_c: int) -> None:
        self._do("temp", offset_c)
        self.temp = offset_c

    @override
    def release_cpu_temp_limit(self) -> None:
        self._do("release temp")
        self.temp = None
