# SPDX-License-Identifier: MIT
"""The records vendors/ passes around: what the loader reads from config/,
what a machine class is built from, and what its capabilities return.

Data only. The interfaces are in protocols.py, the loading in loader.py.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Mapping

if TYPE_CHECKING:
    from vendors.protocols import DockAdapter, DriverAdapter, LightbarAdapter, MachineProtocol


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
    family_data: dict = field(default_factory=dict, repr=False)  # the file outside its variants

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


# -- what a variant has besides its EC -----------------------------------------
#
# Devices the engine drives without a register in between: config/ says
# which this variant has and what they enumerate as; the code that speaks
# to each is in vendors/ (an adapter) or, for a library's device, the
# engine's (hydroc.lighting.keyboard).

@dataclass(frozen=True)
class UsbId:
    vendor: int
    product: int

    @classmethod
    def of(cls, data: Mapping) -> UsbId:
        """From a config/ entry: {vendor, product}."""
        return cls(data["vendor"], data["product"])

    def __str__(self) -> str:
        return f"{self.vendor:04x}:{self.product:04x}"         # as lsusb prints it


@dataclass(frozen=True)
class KeyRow:
    """One visual row of keys, as the keyboard's matrix has it."""
    matrix_row: int
    columns: tuple[int, ...]         # matrix columns, in the order the UI lists the keys
    main: int = 0                    # how many of them are the main block; the rest are the numpad


@dataclass(frozen=True)
class KeyboardLayout:
    function_row: KeyRow             # the UI's f<i> keys
    rows: tuple[KeyRow, ...]         # the UI's m<row>_<i> and p<row>_<i>, number row first

    @classmethod
    def of(cls, data: Mapping) -> KeyboardLayout:
        def row(r: Mapping) -> KeyRow:
            return KeyRow(r["matrix_row"], tuple(r["columns"]), r.get("main", len(r["columns"])))
        return cls(row(data["function_row"]), tuple(row(r) for r in data["rows"]))


Rgb = tuple[int, int, int]


@dataclass(frozen=True)
class KeyboardSpec:
    """A per-key RGB keyboard."""
    controller: str                  # which code drives it: "ite8291" (ite8291r3-ctl)
    usb: tuple[UsbId, ...]           # what it may enumerate as
    layout: KeyboardLayout
    white_balance: Mapping[Rgb, Rgb] = field(default_factory=dict)  # exact colours only

    @classmethod
    def of(cls, data: Mapping) -> KeyboardSpec:
        def rgb(h: str) -> Rgb:
            h = h.lstrip("#")
            return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
        return cls(data["controller"], tuple(UsbId.of(u) for u in data["usb"]),
                   KeyboardLayout.of(data["layout"]),
                   {rgb(w["request"]): rgb(w["send"]) for w in data.get("white_balance", [])})


@dataclass(frozen=True)
class PanelProfile:
    """Where the panel's factory colour calibration is fetched from."""
    url: str                         # the lookup name is appended
    source: str                      # what the stored profile says it came from


@dataclass(frozen=True)
class Peripherals:
    """Everything here may be absent: a variant has what config/ gives it."""
    keyboard: KeyboardSpec | None = None
    lightbar: LightbarAdapter | None = None
    panel: PanelProfile | None = None
    dock: DockAdapter | None = None


# -- what a class is built from ------------------------------------------------

@dataclass(frozen=True)
class VariantData:
    key: str                         # <brand>/<family>/<variant>
    name: str
    chassis: Mapping = field(repr=False)     # config/chassis/<chassis>.yaml
    data: Mapping = field(repr=False)        # the variant, patch applied
    firmware: FirmwareStatus = FirmwareStatus("unverified", None)
    driver: DriverAdapter | None = None      # None: the chassis declares no driver
    peripherals: Peripherals = Peripherals()


# -- what capabilities return --------------------------------------------------

@dataclass(frozen=True)
class Mode:
    id: str
    label: str
    description: str = ""
    icon: str = ""                   # shown before the label: "🚀 Beast"


@dataclass(frozen=True)
class Cooling:
    """What the machine is cooled by: its own fans ("air", the engine's), or
    a dock's, while one is connected."""
    id: str
    label: str
    icon: str = ""

    @property
    def name(self) -> str:
        return f"{self.icon} {self.label}" if self.icon else self.label


@dataclass(frozen=True)
class DockStep:
    """One step of a routine a dock runs: send `frame`, then wait `hold_s`
    seconds before the next."""
    frame: bytes
    hold_s: float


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
class PowerLimit:
    """One CPU power limit a machine lets be set, in watts: "sustained" (what
    the CPU holds) or "short" (what it may burst to), by id."""
    id: str
    label: str
    min_w: int
    max_w: int
    description: str = ""


@dataclass(frozen=True)
class CpuPower:
    """The CPU limits a machine sets. `readable`: whether current_cpu_power()
    can read them back. Without that the engine writes them on every apply
    and never reports them as drift."""
    limits: tuple[PowerLimit, ...]
    readable: bool
    note: str = ""


@dataclass(frozen=True)
class GpuPower:
    """The GPU's configurable power: an offset in watts on top of `base_w`,
    the firmware's own limit (None when unknown)."""
    min_w: int
    max_w: int
    base_w: int | None = None
    note: str = ""


@dataclass(frozen=True)
class FanPoint:
    """One point of a fan curve: the duty (percent) from `up_c` rising,
    kept until the temperature falls back below `down_c`."""
    up_c: int
    down_c: int
    duty: int


@dataclass(frozen=True)
class FanCurves:
    """What a machine's fan curves take. Every curve has between
    `min_points` and `max_points` points, ascending, with a duty from
    `min_duty` to 100 that never falls as the temperature rises.
    `presets`: named curves to start from, each {fan: points}."""
    fans: tuple[str, ...]                        # "cpu", "gpu"
    min_points: int
    max_points: int
    min_duty: int
    max_temp_c: int
    presets: Mapping[str, Mapping[str, tuple[FanPoint, ...]]] = field(default_factory=dict)
    note: str = ""


@dataclass(frozen=True)
class Reading:
    id: str                          # cpu_temp, gpu_temp, fan1, fan2, pwm1, pwm2
    label: str
    unit: str                        # "°C", "RPM", or "PWM" (the raw duty, 0-255)
    value: float | None              # None: unreadable, which is not zero


# -- what a driver adapter reports beyond the capabilities ---------------------

@dataclass(frozen=True)
class HealthCheck:
    """One check of the driver's own, for the doctor: something only this
    chassis's driver can be wrong about."""
    name: str
    ok: bool
    detail: str
    remedy: str | None = None        # for people, when not ok
    reload_fixes: bool = False       # reloading the driver module restores it
    needs_root: bool = False         # unknown, not failed, without root


@dataclass(frozen=True)
class InputKey:
    """A key the driver reports on an input device, found by the device's
    name: event numbers move between boots."""
    device: str                      # the name in /proc/bus/input/devices
    code: int                        # the key code: KEY_F14 is 184
