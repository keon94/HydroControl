# SPDX-License-Identifier: MIT
"""The records vendors/ passes around: what the loader reads from config/,
what a machine class is built from, and what its capabilities return.

Data only. The interfaces are in protocols.py, the loading in loader.py.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Mapping

if TYPE_CHECKING:
    from vendors.protocols import DriverAdapter, MachineProtocol


# -- firmware ------------------------------------------------------------------

@dataclass(frozen=True)
class Firmware:
    """A pair of firmware versions, as DMI reports them and config/ lists
    them. Matched exactly: there are no comparators."""
    ec: str
    bios: str

    @classmethod
    def of(cls, data: Mapping) -> Firmware:
        """From a config/ entry: {ec, bios}."""
        return cls(data["ec"], data["bios"])

    def __str__(self) -> str:
        return f"EC {self.ec} / BIOS {self.bios}"


@dataclass(frozen=True)
class FirmwareStatus:
    status: str                      # "base", "patch" or "unverified"
    running: Firmware | None         # None if unreadable
    note: str | None = None          # what to tell people; None when measured


# -- config/ as loaded ---------------------------------------------------------

@dataclass(frozen=True)
class Schemas:
    """The schema documents, by level, and the registry that resolves
    references across them. Only the loader imports jsonschema."""
    core: dict
    chassis: dict[str, dict]                     # name -> schema document
    brands: dict[str, dict]                      # slug -> schema document
    registry: object = field(default=None, repr=False)   # referencing.Registry


@dataclass(frozen=True)
class Variant:
    """One variant as written, with where it came from."""
    key: str                                     # <brand>/<family>/<variant>
    path: str                                    # its file, relative to config/
    brand: str
    family: str
    chassis: str
    data: dict = field(repr=False)               # the variant as written, patches included
    driver_file: str | None = None               # its file in patches/brands/, absolute
    driver_flags: frozenset | None = None        # the flags that file claims

    @property
    def name(self) -> str:
        return self.data["name"]

    @property
    def base_firmware(self) -> Firmware | None:
        fw = self.data.get("base_firmware")
        return Firmware.of(fw) if fw is not None else None

    @property
    def refused(self) -> str | None:
        """Why nothing may be written to this variant, or None."""
        if self.base_firmware is None:
            return (f"{self.name} has no base_firmware in {self.path}: its data "
                    f"has not been verified on any firmware, so it is shown "
                    f"and read but never written to")
        return None


@dataclass(frozen=True)
class Config:
    variants: dict[str, Variant]                 # by key
    chassis: dict[str, dict]                     # chassis files, by name
    patches_dir: str = ""                        # patches/, beside config/


@dataclass(frozen=True)
class RegisterSet:
    """A variant's registers as some firmware sees them, for checks that
    must hold on every firmware the variant lists."""
    label: str                                   # "" for the base, else which patch
    registers: Mapping


@dataclass(frozen=True)
class Resolved:
    """A variant's data for the firmware running now."""
    variant: Variant
    data: dict = field(repr=False)               # base, with the matching patch applied
    status: str                                  # "base", "patch" or "unverified"
    running: Firmware | None                     # None if unreadable

    @property
    def note(self) -> str | None:
        """What to tell people about the firmware, or None when it was measured."""
        if self.status != "unverified":
            return None
        now = str(self.running) if self.running else "unreadable firmware versions"
        return (f"This firmware ({now}) has not been verified with this "
                f"app; its data was measured on {self.variant.base_firmware}.")


@dataclass(frozen=True)
class Identity:
    """Which variant this machine is, or why none."""
    variant: Variant | None
    why: str                                     # how it was decided, for people


@dataclass(frozen=True)
class Detected:
    """What this machine is, and the object to drive it with, if any.

    `machine` is None whenever nothing may be written: the config is broken,
    no variant matches, or the variant is refused (no base_firmware). The
    daemon still starts and reads what it can; `why` says which.
    """
    machine: MachineProtocol | None
    variant: Variant | None
    why: str
    error: str | None = None                     # a broken config or class, verbatim

    @property
    def name(self) -> str:
        if self.machine is not None:
            return self.machine.name
        return self.variant.name if self.variant is not None else "unidentified machine"


# -- what a class is built from ------------------------------------------------

@dataclass(frozen=True)
class VariantData:
    key: str                         # <brand>/<family>/<variant>
    name: str
    chassis: Mapping = field(repr=False)     # config/chassis/<chassis>.yaml
    data: Mapping = field(repr=False)        # the variant, patch applied
    firmware: FirmwareStatus = FirmwareStatus("unverified", None)
    driver: DriverAdapter | None = None      # None: the chassis declares no driver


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


@dataclass(frozen=True)
class Toggle:
    id: str
    label: str
    description: str = ""


@dataclass(frozen=True)
class ChargeMode:
    id: str
    label: str
    description: str = ""


@dataclass(frozen=True)
class Reading:
    id: str                          # cpu_temp, gpu_temp, fan1, fan2
    label: str
    unit: str                        # "°C" or "RPM"
    value: float | None              # None: unreadable, which is not zero
