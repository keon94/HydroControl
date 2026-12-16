# SPDX-License-Identifier: MIT
"""What the engine codes against: one class per machine variant.

A variant's class holds its runtime logic (the order of steps, waits,
read-backs, safety checks); its data (addresses, values, labels) comes from
config/ as a VariantData. The engine never sees a register or an address,
only capabilities:

    machine = detected.machine
    if machine is not None and machine.supports("modes"):
        machine.apply_mode("office")

Each capability is a set of methods. A class lists the capabilities it has
in CAPABILITIES and overrides exactly their methods; check_class() holds it
to that both ways, so a capability can't be claimed and not built, or built
and not claimed. Anything not overridden raises Unsupported.

Classes register with @variant("<brand>/<family>/<variant>"), the key the
loader builds from the YAML, and the loader checks that every variant with a
base_firmware has a class and every class has a variant.
"""

from __future__ import annotations

from abc import ABC
from dataclasses import dataclass, field
from typing import Mapping


class Unsupported(Exception):
    """This machine doesn't have that capability."""


class MachineError(RuntimeError):
    """A capability refused a request, or the hardware didn't follow it.
    The message is for people, and says whether anything was written."""


# -- the data a class is built from ---------------------------------------------

@dataclass(frozen=True)
class FirmwareStatus:
    status: str                      # "base", "patch" or "unverified"
    running: dict | None             # {ec, bios}, or None if unreadable
    note: str | None = None          # what to tell people; None when measured


@dataclass(frozen=True)
class VariantData:
    key: str                         # <brand>/<family>/<variant>
    name: str
    chassis: Mapping = field(repr=False)     # config/chassis/<chassis>.yaml
    data: Mapping = field(repr=False)        # the variant, patch applied
    firmware: FirmwareStatus = FirmwareStatus("unverified", None)


# -- what capabilities return --------------------------------------------------

@dataclass(frozen=True)
class Mode:
    id: str
    label: str
    description: str = ""


@dataclass(frozen=True)
class GpuMode:
    id: str                          # igpu, dgpu or dynamic
    label: str
    note: str
    writable: bool                   # False: shown when current, never written
    panel: str | None = None         # the GPU vendor driving the panel in it


@dataclass(frozen=True)
class GpuModes:
    modes: tuple[GpuMode, ...]
    recovery: str                    # how to get back if the machine won't boot
    igpu_vendor: str | None = None   # None: GPUs are found by PCI address


# Each capability, and the methods a class must override to have it.
CAPABILITY_METHODS: dict[str, tuple[str, ...]] = {
    "modes": ("modes", "current_mode", "apply_mode"),
    "gpu_mode": ("gpu_modes", "current_gpu_mode", "set_gpu_mode"),
}


class MachineProtocol(ABC):
    CAPABILITIES: frozenset[str] = frozenset()
    KEY: str = ""                    # set by @variant

    def __init__(self, data: VariantData):
        self.data = data

    @property
    def name(self) -> str:
        return self.data.name

    @property
    def firmware(self) -> FirmwareStatus:
        return self.data.firmware

    def supports(self, capability: str) -> bool:
        return capability in self.CAPABILITIES

    def _unsupported(self, capability: str):
        return Unsupported(f"{self.name} has no {capability} capability")

    # -- modes: the machine's own performance modes ---------------------------

    def modes(self) -> list[Mode]:
        """Every mode, in the order the profile button walks them."""
        raise self._unsupported("modes")

    def current_mode(self) -> str | None:
        """The mode the hardware is in now, or None if it reads as none."""
        raise self._unsupported("modes")

    def apply_mode(self, mode: str) -> None:
        """Select `mode` and confirm the firmware took it. Raises
        MachineError if it didn't."""
        raise self._unsupported("modes")

    # -- gpu_mode: the firmware's graphics mode, applied at the next boot -----

    def gpu_modes(self) -> GpuModes:
        raise self._unsupported("gpu_mode")

    def current_gpu_mode(self) -> str | None:
        """The stored mode, or None for a byte no mode has. Raises
        MachineError when the variables can't be read as measured."""
        raise self._unsupported("gpu_mode")

    def set_gpu_mode(self, mode: str) -> bool:
        """Store `mode` for the next boot. False if it was already stored.
        Operating-system checks (a desktop pinned to one GPU) are the
        engine's, and come before this."""
        raise self._unsupported("gpu_mode")


# -- the registry --------------------------------------------------------------

_REGISTRY: dict[str, type[MachineProtocol]] = {}


def variant(key: str):
    """Register a class as the runtime for variant `key`."""
    def register(cls):
        if not (isinstance(cls, type) and issubclass(cls, MachineProtocol)):
            raise TypeError(f"@variant({key!r}): {cls!r} is not a MachineProtocol")
        if key in _REGISTRY and _REGISTRY[key] is not cls:
            raise ValueError(f"@variant({key!r}) is already {_REGISTRY[key].__qualname__}")
        cls.KEY = key
        _REGISTRY[key] = cls
        return cls
    return register


def registered() -> dict[str, type[MachineProtocol]]:
    return dict(_REGISTRY)


def check_class(cls: type[MachineProtocol]) -> list[str]:
    """A class has exactly the methods of the capabilities it declares."""
    problems = []
    who = f"{cls.__module__}.{cls.__qualname__}"
    for cap in sorted(cls.CAPABILITIES - CAPABILITY_METHODS.keys()):
        problems.append(f"{who}: declares {cap!r}, which is not a capability")
    for cap, methods in CAPABILITY_METHODS.items():
        overridden = [m for m in methods
                      if getattr(cls, m) is not getattr(MachineProtocol, m)]
        if cap in cls.CAPABILITIES:
            missing = [m for m in methods if m not in overridden]
            if missing:
                problems.append(f"{who}: declares {cap!r} but doesn't "
                                f"implement {', '.join(missing)}")
        elif overridden:
            problems.append(f"{who}: implements {', '.join(overridden)} "
                            f"without declaring {cap!r}")
    return problems
