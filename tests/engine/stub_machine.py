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

from vendors.models import Detected, GpuMode, GpuModes, Mode, VariantData
from vendors.protocols import MachineError, MachineProtocol

MODES = [Mode("fast", "Fast", "all of it"), Mode("even", "Even"),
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
