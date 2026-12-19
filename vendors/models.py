# SPDX-License-Identifier: MIT
"""The records vendors/ passes around: what the loader reads from config/,
what a machine class is built from, and what its capabilities return.

Data only. The interfaces are in protocols.py, the loading in loader.py.
"""

from __future__ import annotations

import functools
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Mapping, Sequence

if TYPE_CHECKING:
    from vendors.protocols import (DockAdapter, DriverAdapter, KernelAdapter, LightbarAdapter,
                                   MachineProtocol)


# -- firmware ------------------------------------------------------------------

# The two firmwares a variant's data depends on, each with its own section
# of the variant: the EC's registers and the BIOS's UEFI variables and SMU.
PARTS = ("ec", "bios")
UNBOUNDED = -1                       # in config/: no limit on that side


@functools.cache
def _version_key():
    """Firmware versions compared as versions: runs of digits by value, the
    rest as text, so 1.9 < 1.50 and N.1.9ELUK < N.1.11ELU08. natsort is
    checked by the loader before any range exists."""
    from natsort import natsort_keygen
    return natsort_keygen()


@dataclass(frozen=True)
class VersionRange:
    """Firmware versions from `lo` to `hi`, both included, compared as
    versions (_version_key). None: no limit on that side."""
    lo: str | None
    hi: str | None

    @classmethod
    def of(cls, versions: Sequence) -> VersionRange:
        """From config/'s [min, max], or [version] for min = max."""
        lo, hi = versions[0], versions[-1]
        return cls(None if lo == UNBOUNDED else lo, None if hi == UNBOUNDED else hi)

    def __contains__(self, version: object) -> bool:
        if not isinstance(version, str):
            return False
        return _at_most(self.lo, version) and _at_most(version, self.hi)

    def overlaps(self, other: VersionRange) -> bool:
        return _at_most(self.lo, other.hi) and _at_most(other.lo, self.hi)

    @property
    def backwards(self) -> bool:
        """Whether lo is above hi, which holds no version."""
        return not _at_most(self.lo, self.hi)

    def __str__(self) -> str:
        if self.lo == self.hi and self.lo is not None:
            return self.lo
        return f"{self.lo or 'any'} to {self.hi or 'any'}"


def _at_most(a: str | None, b: str | None) -> bool:
    """a <= b as versions; a missing limit is always within."""
    key = _version_key()
    return a is None or b is None or key(a) <= key(b)


@dataclass(frozen=True)
class Firmware:
    """The running firmware versions, as DMI reports them. None: unreadable."""
    ec: str | None
    bios: str | None

    def part(self, name: str) -> str | None:
        return getattr(self, name)

    def __str__(self) -> str:
        return f"EC {self.ec or 'unreadable'} / BIOS {self.bios or 'unreadable'}"


@dataclass(frozen=True)
class FirmwareStatus:
    """Whether each firmware's data was measured on the running version:
    "base" (in the section's versions), "patch" (in a patch's), or
    "unverified" (neither; the base data is used)."""
    ec: str = "unverified"
    bios: str = "unverified"
    running: Firmware | None = None
    note: str | None = None          # what to tell people; None when measured

    @property
    def status(self) -> str:
        """The two as one: unverified if either is."""
        both = (self.ec, self.bios)
        return "unverified" if "unverified" in both else "patch" if "patch" in both else "base"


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
class Gpu:
    """One display controller: who made it, and its name in the PCI ID list
    ("" when the list has none)."""
    vendor: str
    name: str = ""


@dataclass(frozen=True)
class Silicon:
    """The running machine's CPU and GPUs (vendors.silicon.read()), makers
    by the names config/ uses: "amd", "intel", "nvidia"."""
    cpu_vendor: str | None = None                # None: not read
    cpu_name: str = ""                           # /proc/cpuinfo's model name
    gpus: tuple[Gpu, ...] = ()


@dataclass(frozen=True)
class Variant:
    """One variant as written, with where it came from."""
    key: str                                     # <brand>/<family>/<model>-<cpu>-<gpu>, first models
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


    def versions(self, part: str) -> VersionRange:
        """The versions of `part` ("ec" or "bios") its section was measured on."""
        return VersionRange.of(self.data[part]["versions"])

    @property
    def refused(self) -> str | None:
        """Why nothing may be written to this variant, or None."""
        why = self.data.get("refused")
        if why is None:
            return None
        return (f"{self.name} is refused in {self.path}: {why.strip()} It is "
                f"shown and read, but never written to")

    @property
    def untested(self) -> str | None:
        """Why its class hasn't been run on the machine, or None."""
        why = self.data.get("untested")
        return " ".join(why.split()) if why else None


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
    data: dict = field(repr=False)               # flat: both sections, patches applied
    ec: str                                      # "base", "patch" or "unverified"
    bios: str
    running: Firmware | None                     # None if unreadable

    @property
    def note(self) -> str | None:
        """What to tell people about the firmware, or None when it was measured."""
        off = [p for p in PARTS if getattr(self, p) == "unverified"]
        if not off:
            return None
        now = [f"{p.upper()} {(self.running.part(p) if self.running else None) or 'unreadable'}"
               for p in off]
        was = [f"{p.upper()} {self.variant.versions(p)}" for p in off]
        return (f"This firmware ({', '.join(now)}) has not been verified with "
                f"this app; its data was measured on {', '.join(was)}.")

    def status(self) -> FirmwareStatus:
        return FirmwareStatus(self.ec, self.bios, self.running, self.note)


@dataclass(frozen=True)
class Identity:
    """Which variant this machine is, or why none."""
    variant: Variant | None
    why: str                                     # how it was decided, for people
    checked: bool = True                         # False: something kept it from deciding


@dataclass(frozen=True)
class Detected:
    """What this machine is, and the object to drive it with, if any.

    `machine` is None whenever nothing may be written: the config is broken,
    no variant matches, or the variant is refused (its `refused`). The
    daemon still starts and reads what it can; `why` says which. `checked`
    is False when that's a fault rather than an answer: config/ or a class
    is broken, or the chassis couldn't be read to confirm a DMI match.
    """
    machine: MachineProtocol | None
    variant: Variant | None
    why: str
    error: str | None = None                     # a broken config or class, verbatim
    checked: bool = True                         # False: it couldn't be decided whether
                                                 # this machine is supported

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
# engine's (engine.lighting.keyboard).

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
    firmware: FirmwareStatus = FirmwareStatus()
    driver: DriverAdapter | None = None      # None: the chassis declares no driver
    peripherals: Peripherals = Peripherals()
    kernel: tuple[KernelAdapter, ...] = ()   # what Linux itself offers, asked last


# -- what capabilities return --------------------------------------------------

@dataclass(frozen=True)
class Mode:
    id: str
    label: str
    description: str = ""
    icon: str = ""                   # shown before the label: "🚀 Beast"
    refused_on: tuple[str, ...] = ()  # power sources the firmware won't take it on
    # What the mode's built-in preset holds the CPU to, limit id -> watts;
    # None leaves the CPU to the firmware's own for the mode.
    cpu_power_w: Mapping[str, int] | None = field(default=None, hash=False)

    @classmethod
    def from_config(cls, key: str, raw: Mapping) -> Mode:
        """A mode as config/ describes it (core.yaml's mode)."""
        cpu = raw.get("cpu_power")
        return cls(key, raw["label"], raw.get("description", "").strip(),
                   raw.get("icon", ""), tuple(raw.get("refused_on", ())),
                   dict(cpu) if cpu is not None else None)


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
class DockLightEffect:
    """One effect a dock's light runs: its name, its label for people, and
    whether it runs on its own colours (the colour given is ignored)."""
    name: str
    label: str
    own_colors: bool = False


@dataclass(frozen=True)
class DockLight:
    """A dock's light: `effect`, one of the dock's light effects, in `color`
    ("#RRGGBB", upper case); off when `effect` is None. ValueError for a
    colour that isn't one."""
    effect: str | None
    color: str = "#000000"

    def __post_init__(self) -> None:
        c = self.color
        if not (isinstance(c, str) and len(c) == 7 and c[0] == "#"
                and all(ch in "0123456789abcdefABCDEF" for ch in c[1:])):
            raise ValueError(f"colour {c!r} isn't #RRGGBB")
        object.__setattr__(self, "color", c.upper())

    @property
    def rgb(self) -> tuple[int, int, int]:
        return tuple(int(self.color[i:i + 2], 16) for i in (1, 3, 5))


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
    """An on/off setting. `excludes`: the toggles the driver refuses on
    at the same time as this one."""
    id: str
    label: str
    description: str = ""
    excludes: tuple[str, ...] = ()


@dataclass(frozen=True)
class ChargeMode:
    id: str
    label: str
    description: str = ""
    limit_pct: int | None = None     # the charge it stops at, per config/; None unknown


@dataclass(frozen=True)
class PowerLimit:
    """One CPU power limit a machine lets be set, in watts: "sustained" (what
    the CPU holds), "short" (what it may burst to) or "peak", by id.
    `step_w`: the watts it's set in (2 where the register is at half scale)."""
    id: str
    label: str
    min_w: int
    max_w: int
    description: str = ""
    step_w: int = 1


@dataclass(frozen=True)
class CpuPower:
    """The CPU limits a machine sets. `readable`: whether current_cpu_power()
    can read them back. Without that the engine writes them on every apply
    and never reports them as drift."""
    limits: tuple[PowerLimit, ...]
    readable: bool
    note: str = ""


@dataclass(frozen=True)
class CpuTempLimit:
    """How far below its maximum (TjMax) the CPU may be made to slow itself,
    in °C: an offset from `min_c` to `max_c`. The label and description are
    the machine's, for the page."""
    label: str
    description: str
    min_c: int
    max_c: int
    note: str = ""


@dataclass(frozen=True)
class CpuFreqRange:
    """The range the CPU's clock can be held to, in MHz: the lowest any
    core can run at and the highest any can boost to."""
    min_mhz: int
    max_mhz: int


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
