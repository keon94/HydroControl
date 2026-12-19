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
and not claimed.

A capability the class leaves out falls back to the chassis's kernel driver,
when the chassis declares one (docs/declarative-vendors.md, "The kernel
driver"): VariantData.driver is its DriverAdapter, and the methods the class
doesn't override ask it. After that, to Linux itself: a few capabilities
are a standard kernel interface, the same on every machine (the CPU's
frequency range, through cpufreq), and VariantData.kernel holds a
KernelAdapter for each. So, in order:

  1. the class has it (from config/): source(cap) == "config"
  2. else the driver offers it now:   source(cap) == "driver"
  3. else Linux offers it:            source(cap) == "kernel"
  4. else it's unsupported:           source(cap) is None, and
                                       unavailable(cap) says why

The driver's answer is live: it changes when the driver is bound or not,
so ask supports() when it matters, not once at startup.

Classes register with @variant("<brand>/<family>/<variant>"), the key the
loader builds from the YAML, and the loader checks that every variant not
refused has a class and every class has a variant.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import replace
from collections.abc import Mapping
from types import MappingProxyType

from vendors.compat import override
from vendors.models import (ChargeMode, Cooling, CpuFreqRange, CpuPower, CpuTempLimit, DockLight, DockLightEffect, DockStep,
                            FanCurves, FanPoint, FirmwareStatus, GpuModes, GpuPower, HealthCheck, InputKey, Mode, Reading,
                            Toggle, VariantData)


class Unsupported(Exception):
    """This machine doesn't have that capability."""


class MachineError(RuntimeError):
    """A capability refused a request, or the hardware didn't follow it.
    The message is for people, and says whether anything was written."""


# Each capability, and the methods a class must override to have it.
CAPABILITY_METHODS: dict[str, tuple[str, ...]] = {
    "modes": ("modes", "current_mode", "apply_mode"),
    "gpu_mode": ("gpu_modes", "current_gpu_mode", "set_gpu_mode"),
    "toggles": ("toggles", "toggle", "set_toggle"),
    "charge_modes": ("charge_modes", "current_charge_mode", "set_charge_mode"),
    "charge_limit": ("charge_limit", "set_charge_limit"),
    "sensors": ("sensors",),
    "fan_boost": ("fan_boost", "set_fan_boost"),
    "fan_curve": ("fan_curves", "current_fan_curves", "set_fan_curves",
                  "release_fan_curves"),
    "cpu_power": ("cpu_power", "current_cpu_power", "set_cpu_power",
                  "release_cpu_power"),
    "cpu_temp_limit": ("cpu_temp_limit", "current_cpu_temp_limit",
                       "set_cpu_temp_limit", "release_cpu_temp_limit"),
    "gpu_power": ("gpu_power", "current_gpu_power", "set_gpu_power",
                  "release_gpu_power"),
    "cpu_freq": ("cpu_freq", "current_cpu_freq", "set_cpu_freq",
                 "release_cpu_freq"),
}


class _Capabilities(ABC):
    """The capability methods, each unsupported until overridden. Shared by
    the machine classes and the driver adapters, so both have one shape."""

    @abstractmethod
    def _unsupported(self, capability: str) -> Exception:
        """The exception to raise for a capability this doesn't have."""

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

    # -- toggles: on/off keyboard and power settings --------------------------

    def toggles(self) -> list[Toggle]:
        """The toggles this machine has now."""
        raise self._unsupported("toggles")

    def toggle(self, toggle: str) -> bool | None:
        """On or off, or None if it can't be read."""
        raise self._unsupported("toggles")

    def set_toggle(self, toggle: str, on: bool) -> None:
        """Set it and read it back. MachineError if refused or not held."""
        raise self._unsupported("toggles")

    # -- charge_modes: how the battery charges --------------------------------

    def charge_modes(self) -> list[ChargeMode]:
        raise self._unsupported("charge_modes")

    def current_charge_mode(self) -> str | None:
        raise self._unsupported("charge_modes")

    def set_charge_mode(self, mode: str) -> None:
        raise self._unsupported("charge_modes")

    # -- charge_limit: the percentage charging stops at -----------------------

    def charge_limit(self) -> int | None:
        raise self._unsupported("charge_limit")

    def set_charge_limit(self, percent: int) -> None:
        raise self._unsupported("charge_limit")

    # -- sensors: temperatures and fan speeds, read-only ----------------------

    def sensors(self) -> list[Reading]:
        raise self._unsupported("sensors")

    # -- fan_boost: the fans run harder at the same temperature ---------------

    def fan_boost(self) -> bool | None:
        """On or off, or None if it can't be read."""
        raise self._unsupported("fan_boost")

    def set_fan_boost(self, on: bool) -> None:
        """Set it and read it back. Writing the mode may clear it, so the
        engine sets it after the mode."""
        raise self._unsupported("fan_boost")

    # The three groups below are each either the firmware's ("system", the
    # default) or the user's. A release hands the group back to the
    # firmware, as it would be with nothing set: the engine calls it once,
    # when the user switches the group back to system, and never otherwise,
    # since other software may be driving the group meanwhile.

    # -- fan_curve: the user's fan curves in place of the firmware's -----------

    def fan_curves(self) -> FanCurves:
        """What the curves take."""
        raise self._unsupported("fan_curve")

    def current_fan_curves(self) -> dict[str, tuple[FanPoint, ...]] | None:
        """The curves in force by fan, or None while the firmware's own run."""
        raise self._unsupported("fan_curve")

    def set_fan_curves(self, curves: dict[str, tuple[FanPoint, ...]]) -> None:
        """Put these curves in force (every fan of fan_curves().fans), already
        checked against fan_curves() by the engine. Checks again, and reads
        back; MachineError says what was left in force."""
        raise self._unsupported("fan_curve")

    def release_fan_curves(self) -> None:
        raise self._unsupported("fan_curve")

    # -- cpu_power: the CPU's power limits -------------------------------------

    def cpu_power(self) -> CpuPower:
        raise self._unsupported("cpu_power")

    def current_cpu_power(self) -> dict[str, int] | None:
        """Each limit in force, in watts, by id; None if they can't be read
        back (cpu_power().readable is False)."""
        raise self._unsupported("cpu_power")

    def set_cpu_power(self, watts: dict[str, int]) -> None:
        """Set the limits named, in watts by id; the others are left as they
        are. MachineError if one is out of range or refused."""
        raise self._unsupported("cpu_power")

    def release_cpu_power(self) -> None:
        raise self._unsupported("cpu_power")

    # -- cpu_temp_limit: how far below TjMax the CPU slows itself --------------

    def cpu_temp_limit(self) -> CpuTempLimit:
        raise self._unsupported("cpu_temp_limit")

    def current_cpu_temp_limit(self) -> int | None:
        """The offset in force in °C, or None while it's the firmware's."""
        raise self._unsupported("cpu_temp_limit")

    def set_cpu_temp_limit(self, offset_c: int) -> None:
        """Slow the CPU `offset_c` °C below TjMax. MachineError if it's
        outside cpu_temp_limit() or refused."""
        raise self._unsupported("cpu_temp_limit")

    def release_cpu_temp_limit(self) -> None:
        """Give the CPU's throttle point back to the firmware."""
        raise self._unsupported("cpu_temp_limit")

    # -- gpu_power: the GPU's configurable power on top of its base ------------

    def gpu_power(self) -> GpuPower:
        raise self._unsupported("gpu_power")

    def current_gpu_power(self) -> int | None:
        """The offset in force in watts, or None while it's the firmware's."""
        raise self._unsupported("gpu_power")

    def set_gpu_power(self, offset_w: int) -> None:
        raise self._unsupported("gpu_power")

    def release_gpu_power(self) -> None:
        raise self._unsupported("gpu_power")

    # -- cpu_freq: the range the CPU's clock is held to ------------------------

    def cpu_freq(self) -> CpuFreqRange:
        """The range the hardware allows, in MHz."""
        raise self._unsupported("cpu_freq")

    def current_cpu_freq(self) -> dict[str, int] | None:
        """The range in force, {"min": MHz, "max": MHz}; None if unread."""
        raise self._unsupported("cpu_freq")

    def set_cpu_freq(self, mhz: Mapping[str, int]) -> None:
        """Hold the clock to {"min": MHz, "max": MHz}. MachineError if it's
        outside cpu_freq(), upside down, or refused."""
        raise self._unsupported("cpu_freq")

    def release_cpu_freq(self) -> None:
        """Give the clock its whole range back."""
        raise self._unsupported("cpu_freq")


class DriverAdapter(_Capabilities):
    """A chassis's kernel driver, as the capabilities it offers through
    sysfs. Built by the loader for a chassis that declares `driver:`."""

    def __init__(self, module: str):
        self.module = module

    @abstractmethod
    def bound(self) -> bool:
        """The driver is loaded and bound to this machine."""

    @abstractmethod
    def offers(self, capability: str) -> bool:
        """The driver has `capability` on this machine now."""

    def health(self) -> list[HealthCheck]:
        """Checks only this driver can fail, for the doctor. None by default."""
        return []

    def profile_button(self) -> InputKey | None:
        """The key the profile button sends, or None without one."""
        return None

    def known_toggles(self) -> list[Toggle]:
        """Every toggle this driver can provide, bound or not, so a saved
        setting for one can be told apart from one nobody provides."""
        return []

    def requires(self) -> list[str]:
        """Other kernel modules the chassis needs loaded, by name. None by default."""
        return []

    def why_not(self, capability: str) -> str:
        if not self.bound():
            return (f"needs the {self.module} driver, which isn't bound "
                    f"(`make repair` rebuilds it)")
        return f"the {self.module} driver doesn't offer {capability} on this machine"

    @override
    def _unsupported(self, capability: str) -> Exception:
        return Unsupported(self.why_not(capability))


class LightbarAdapter(ABC):
    """A light bar: one colour, a few effects. Built by the loader from a
    variant's `peripherals.lightbar`. Every write returns "" on success,
    else why, for people: the bar reports nothing back to check."""

    max_brightness: int = 100

    @abstractmethod
    def __str__(self) -> str:
        """The device, for people: its controller and USB id."""

    @abstractmethod
    def present(self) -> bool:
        """The device is there to be written."""

    @abstractmethod
    def modes(self) -> tuple[str, ...]:
        """The effects it runs, by name; "off" is not one of them."""

    @abstractmethod
    def effect(self, mode: str, speed: int = 5, brightness: int = 100,
               rgb: tuple[int, int, int] | None = None, direction: int = 0) -> str:
        """Run an effect at `brightness` (0 is off), in `rgb` where the
        effect takes a colour. `speed` runs 1 (fastest) to 10."""

    @abstractmethod
    def off(self) -> str:
        """Turn it off."""


class DockAdapter(ABC):
    """A Bluetooth LE cooling dock, as the frames its protocol takes.
    Built by the loader from a family's `dock`. Pure: the BLE link is the
    engine's (engine.dock.service)."""

    name: str                        # what it advertises as, matched as a substring
    cooling: Cooling                 # what cools the machine while it's connected
    tx_uuid: str                     # the characteristic frames are written to
    rx_uuid: str                     # the one it notifies on
    fan_range: tuple[int, int]       # percent
    pump_modes: tuple[str, ...]      # lowest to highest
    pump_volts: Mapping[str, float]  # each mode's voltage, those known
    default_fan: int                 # what to ask for before anyone has
    default_pump: str
    pump_off: str | None = None      # the mode that stops the pump, if one is known
    pump_caution: Mapping[str, str] = MappingProxyType({})   # a warning per mode, those with one
    light_effects: tuple[DockLightEffect, ...] = ()   # its light's, none without one
    default_light: DockLight | None = None   # what the connect sequence sets it to

    @abstractmethod
    def fan_frame(self, speed: int) -> bytes:
        """The fan at `speed` percent; ValueError outside fan_range."""

    @abstractmethod
    def pump_frame(self, mode: str) -> bytes:
        """The pump in `mode`, one of pump_modes; ValueError otherwise."""

    @abstractmethod
    def status_frame(self) -> bytes:
        """A status poll, which also keeps the link up."""

    @abstractmethod
    def init_frames(self) -> tuple[bytes, ...]:
        """What it needs before it takes anything else. Sent twice."""

    def init_trailer(self) -> bytes:
        """Sent once, after the first pass of init_frames. None by default."""
        return b""

    def light_effects_of(self, unit: str) -> tuple[DockLightEffect, ...]:
        """The effects the unit advertising as `unit` runs ("" if not yet
        known). By default, all of them."""
        return self.light_effects

    def light_frames(self, light: DockLight, unit: str) -> tuple[bytes, ...]:
        """The frames that set the light of the unit advertising as `unit`
        to `light`, in order. ValueError for an effect that unit hasn't, or
        a dock without a light, the default."""
        raise ValueError("this dock has no light")

    def is_dock(self, name: str) -> bool:
        """Whether a Bluetooth device called `name` is this dock: by
        default, `name` holds what it advertises as, in any case."""
        return bool(name) and self.name.casefold() in name.casefold()

    def describe(self, frame: bytes) -> str:
        """A frame, for logs."""
        return frame.hex(" ")

    def prime_steps(self) -> tuple[DockStep, ...]:
        """The fill (priming) routine, which runs coolant through the loop to
        push air out of it: each frame and how long to hold it. Empty when
        the dock has none, the default."""
        return ()

    def prime_end(self) -> bytes:
        """What ends the fill routine, however it ends: done, cancelled, or
        the link stopping. Sent before the curves take over again."""
        return b""

    def flow_of(self, notification: bytes) -> bool | None:
        """Whether a notification from the dock reports coolant flowing:
        True, False, or None when it isn't a flow report."""
        return None


class KernelAdapter(_Capabilities):
    """A capability Linux itself has on any machine, through a standard
    kernel interface. Asked after the class and its chassis's driver.
    `CAPABILITIES`: the ones it can have, offered or not."""

    CAPABILITIES: frozenset[str] = frozenset()

    @abstractmethod
    def offers(self, capability: str) -> bool:
        """The kernel has `capability` on this machine now."""

    def why_not(self, capability: str) -> str:
        return f"the kernel doesn't offer {capability} on this machine"

    @override
    def _unsupported(self, capability: str) -> Exception:
        return Unsupported(self.why_not(capability))


class MachineProtocol(_Capabilities):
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
        return self.source(capability) is not None

    def source(self, capability: str) -> str | None:
        """Where `capability` comes from: "config" (this class), "driver"
        (the kernel driver, for what the class leaves out), "kernel" (Linux
        itself, for what neither has), or None: also where config/ withholds
        it."""
        if capability in self._withheld():
            return None
        if capability in self.CAPABILITIES:
            return "config"
        if capability not in CAPABILITY_METHODS:
            return None
        d = self.data.driver
        if d is not None and d.offers(capability):
            return "driver"
        if self._kernel(capability) is not None:
            return "kernel"
        return None

    def withholds(self, capability: str) -> bool:
        """config/ withholds `capability` here: the firmware ignores it."""
        return capability in self._withheld()

    def _withheld(self) -> Mapping[str, str]:
        """What config/ says the firmware ignores here, though the driver or
        the kernel offers it: by capability, with why."""
        return self.data.data.get("withheld") or {}

    def _kernel(self, capability: str) -> KernelAdapter | None:
        """The kernel adapter that offers `capability` now, if one does."""
        return next((k for k in self.data.kernel if k.offers(capability)), None)

    def unavailable(self, capability: str) -> str | None:
        """Why `capability` is unsupported, for people; None if it isn't."""
        if self.supports(capability):
            return None
        if capability in self._withheld():
            return self._withheld()[capability]
        k = next((k for k in self.data.kernel if capability in k.CAPABILITIES), None)
        if k is not None:
            return k.why_not(capability)
        d = self.data.driver
        if d is not None and capability in CAPABILITY_METHODS:
            return d.why_not(capability)
        return f"{self.name} has no {capability} capability"

    @override
    def _unsupported(self, capability: str) -> Exception:
        why = self.unavailable(capability) or f"{capability} is supported"
        return Unsupported(why if self.data.driver is None
                           else f"{self.name}, {capability}: {why}")


def _from_driver(capability: str, name: str):
    """MachineProtocol's `name`: the driver's while it offers the
    capability, else the kernel's while that does."""
    def method(self, *args, **kwargs):
        src = self.source(capability)
        if src == "driver":
            return getattr(self.data.driver, name)(*args, **kwargs)
        if src == "kernel":
            return getattr(self._kernel(capability), name)(*args, **kwargs)
        raise self._unsupported(capability)
    method.__name__ = method.__qualname__ = name
    method.__doc__ = getattr(_Capabilities, name).__doc__
    return method


for _cap, _names in CAPABILITY_METHODS.items():
    for _name in _names:
        setattr(MachineProtocol, _name, _from_driver(_cap, _name))
del _cap, _names, _name

_driver_charge_modes = MachineProtocol.charge_modes


def _charge_modes(self: MachineProtocol) -> list[ChargeMode]:
    """The driver's charging modes, each with the charge it stops at where
    the variant's `charge_limits` gives it: the firmware reports none."""
    limits = self.data.data.get("charge_limits") or {}
    return [replace(c, limit_pct=limits.get(c.id, c.limit_pct))
            for c in _driver_charge_modes(self)]


_charge_modes.__name__ = _charge_modes.__qualname__ = "charge_modes"
MachineProtocol.charge_modes = _charge_modes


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
