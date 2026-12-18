# SPDX-License-Identifier: MIT
"""The uniwill-laptop kernel driver, as HydroControl sees it.

Two halves:

- The machine files in patches/brands/ (docs/declarative-vendors.md, "The
  kernel driver"): `parse()` reads one, and `problems()` holds it to its
  variant in config/: flags the chassis file knows, a DMI match that binds
  every machine the variant matches, and no `rw` register the driver writes.
- The adapter (`Driver`, below): what the driver offers at runtime through
  sysfs, for the capabilities a variant leaves out of config/.

This module reads the patch files as text; it never compiles or loads
anything. The patch files are GPL; this file is not derived from them.
"""

from __future__ import annotations

import glob
import os
import re
from typing import Mapping

from vendors.chassis.uniwill.models import DmiMatch, MachineFile, Sensor
from vendors.compat import override
from vendors.models import ChargeMode, HealthCheck, InputKey, Reading, RegisterSet, Toggle
from vendors.protocols import DriverAdapter, MachineError, Unsupported

# -- the machine files ---------------------------------------------------------

FEATURE_PREFIX = "UNIWILL_FEATURE_"

_COMMENT = re.compile(r"/\*.*?\*/|//[^\n]*", re.S)
_CALL = re.compile(
    r'^UNIWILL_MACHINE\(\s*(?P<id>[A-Za-z_][A-Za-z0-9_]*)\s*,'
    r'\s*"(?P<ident>[^"\\]*)"\s*,'
    r'\s*MATCH\((?P<matches>[^()]*(?:\([^()]*\)[^()]*)*)\)\s*,'   # one level of (...)
    r'(?P<flags>[^()]+)\)$', re.S)
_MATCH = re.compile(r'(DMI_MATCH|DMI_EXACT_MATCH)\(\s*DMI_([A-Z_]+)\s*,\s*"([^"\\]*)"\s*\)')


def parse(text: str) -> MachineFile:
    """One UNIWILL_MACHINE(...) call and nothing else, or ValueError."""
    body = " ".join(_COMMENT.sub(" ", text).split())
    m = _CALL.match(body)
    if not m:
        raise ValueError("not exactly one UNIWILL_MACHINE(id, \"name\", MATCH(...), flags) call")
    found = list(_MATCH.finditer(m["matches"]))
    rest = _MATCH.sub("", m["matches"]).replace(",", "").strip()
    if not found or rest:
        raise ValueError("MATCH(...) holds only DMI_MATCH and DMI_EXACT_MATCH entries")
    matches = tuple(DmiMatch(f.group(2).lower(), f.group(1) == "DMI_EXACT_MATCH", f.group(3))
                    for f in found)
    flags = [f.strip() for f in m["flags"].split("|")]
    bad = [f for f in flags if not re.fullmatch(FEATURE_PREFIX + r"[A-Z0-9_]+", f)]
    if bad or not flags:
        raise ValueError(f"flags must be {FEATURE_PREFIX}* joined by |, not {bad or 'nothing'}")
    return MachineFile(m["id"], m["ident"], matches,
                       frozenset(f[len(FEATURE_PREFIX):].lower() for f in flags))


def owned(machine: MachineFile, writes: Mapping) -> dict[int, str]:
    """Each register the driver writes on this machine, and why."""
    out = {a: "the driver, always" for a in writes["always"]}
    for flag in sorted(machine.flags):
        for a in writes["features"].get(flag, []):
            out.setdefault(a, f"the driver's {flag} flag")
    return out


def _rw_bytes(registers: Mapping) -> dict[int, str]:
    out = {}
    for name, reg in registers.items():
        if reg.get("access") == "rw":
            for a in range(reg["addr"], reg["addr"] + (reg.get("length") or reg.get("width") or 1)):
                out[a] = name
    return out


def problems(machine: MachineFile, driver: Mapping, variant: Mapping,
             register_sets: list[RegisterSet], where: str) -> list[str]:
    """A machine file against its variant.

    `register_sets` is the variant's registers, then each firmware patch's
    applied, labelled for the message."""
    out = []
    known = driver["writes"]["features"]
    for flag in sorted(machine.flags - known.keys()):
        out.append(f"{where}: {FEATURE_PREFIX}{flag.upper()} is not in the chassis "
                   f"file's driver.writes.features, so what it writes is unknown")
    dmi = variant.get("match", {}).get("dmi", {})
    for m in machine.matches:
        values = dmi.get(m.field)
        if not values:
            out.append(f"{where}: matches DMI {m.field}, which the variant's match.dmi doesn't have")
            continue
        for v in values:
            if not m.accepts(v):
                how = "is not" if m.exact else "doesn't contain"
                out.append(f"{where}: the variant matches {m.field} {v!r}, which "
                           f"{how} {m.value!r}: the driver wouldn't bind it")
    taken = owned(machine, driver["writes"])
    for rs in register_sets:
        for a, name in sorted(_rw_bytes(rs.registers).items()):
            if a in taken:
                out.append(f"{where}: {rs.label}registers/{name} is rw, but 0x{a:04X} is "
                           f"written by {taken[a]}; drop the flag, or make it ro")
    return out


# -- the adapter ---------------------------------------------------------------

PLATFORM = "sys/bus/platform/devices/INOU0000:00"
BATTERY = "sys/class/power_supply/BAT0"
HWMON = "sys/class/hwmon"
HWMON_NAME = "uniwill"                  # the driver's hwmon device
CTGP_OFFSET = "ctgp_offset"             # under PLATFORM, with the nvidia_ctgp_control flag

# The driver refuses both of these on at once.
EXCLUSIVE = ("ac_auto_boot", "usb_powershare_high")

# The platform attributes, as toggles. The ids are the attribute names, which
# saved profiles already use. The driver creates each only when the machine's
# descriptor claims its flag, so what exists is what this machine has.
TOGGLES = (
    Toggle("fn_lock", "Fn lock", "The top row acts as F1-F12 without Fn."),
    Toggle("super_key_enable", "Super key", "The Super (Windows) key works."),
    Toggle("touchpad_toggle_enable", "Touchpad toggle key",
           "The key that turns the touchpad off works."),
    Toggle("ac_auto_boot", "Boot on AC", "The machine starts when power is plugged in.",
           excludes=("usb_powershare_high",)),
    Toggle("usb_powershare_high", "USB power share",
           "USB ports charge devices while the machine is off.",
           excludes=("ac_auto_boot",)),
)

# The kernel's charge_types tokens, as the Windows app names them. From
# tuxedo-drivers: EC 0 = high capacity, 1 = balanced, 2 = stationary. The
# kernel's names mislead: Long_Life is "Balanced", not "Long haul".
CHARGE_MODES = {
    "Standard": ChargeMode("long_haul", "Long haul", "Charges to full capacity."),
    "Long_Life": ChargeMode("balanced", "Balanced", "Stops short of full, for battery life."),
    "Trickle": ChargeMode("stationary", "Stationary", "For a machine that stays plugged in."),
}

# The driver labels the fans Main and Secondary; on the machines measured fan
# 1 cools the CPU and fan 2 the GPU. pwm<n> is the duty the EC is driving.
SENSORS = (Sensor("cpu_temp", "temp1", "°C", 1000), Sensor("gpu_temp", "temp2", "°C", 1000),
           Sensor("fan1", "fan1", "RPM"), Sensor("fan2", "fan2", "RPM"),
           Sensor("pwm1", "pwm1", "PWM", file="pwm1"), Sensor("pwm2", "pwm2", "PWM", file="pwm2"))

# The profile button: KEY_F14 on the driver's WMI hotkeys device.
PROFILE_BUTTON = InputKey("Uniwill WMI hotkeys", 184)

# The EC's "host software is in control" switch: 0x0741 bit 0. The driver
# sets it when it loads and clears it when it unloads; with it clear the EC
# accepts writes and ignores them (README.md, "0x0741 bit 0").
HOST_CONTROL, HOST_CONTROL_BIT = 0x0741, 0x01


def _read(path: str) -> str | None:
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read().strip()
    except (OSError, UnicodeDecodeError):
        return None


class Driver(DriverAdapter):
    """uniwill-laptop through sysfs. Reads are safe unprivileged; writes need
    root and go through the driver, never to the EC directly, so its cached
    state and resume restore stay right."""

    def __init__(self, block: Mapping, root: str = "/"):
        super().__init__(block["module"])
        self.root = root
        self._requires = tuple(block.get("requires", ()))

    def _path(self, *parts: str) -> str:
        return os.path.join(self.root, *parts)

    @override
    def bound(self) -> bool:
        # INOU0000:00 is ACPI's, there with or without a driver; the
        # `driver` link is the binding.
        return os.path.islink(self._path(PLATFORM, "driver"))

    @override
    def offers(self, capability: str) -> bool:
        if not self.bound():
            return False
        if capability == "toggles":
            return bool(self.toggles())
        if capability == "charge_modes":
            return os.path.exists(self._path(BATTERY, "charge_types"))
        if capability == "charge_limit":
            return os.path.exists(self._path(BATTERY, "charge_control_end_threshold"))
        if capability == "sensors":
            return self._hwmon() is not None
        return False

    @staticmethod
    def _write(path: str, value: str) -> None:
        # sysfs can't create files, so a missing attribute fails as EACCES;
        # name the real cause instead.
        if not os.path.exists(path):
            raise MachineError(f"{path} doesn't exist; nothing was written")
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(value)
        except PermissionError:
            raise MachineError(f"writing {path} needs root; nothing was written") from None
        except OSError as e:
            raise MachineError(f"the driver refused {value!r} for {path}: "
                               f"{e.strerror or e}") from None

    def _require(self, capability: str) -> None:
        if not self.offers(capability):
            raise self._unsupported(capability)

    # -- toggles -------------------------------------------------------------

    @override
    def requires(self) -> list[str]:
        return list(self._requires)

    @override
    def known_toggles(self) -> list[Toggle]:
        return list(TOGGLES)

    @override
    def toggles(self) -> list[Toggle]:
        if not self.bound():
            return []
        return [t for t in TOGGLES if os.path.exists(self._path(PLATFORM, t.id))]

    def _toggle_path(self, toggle: str) -> str:
        self._require("toggles")
        if toggle not in {t.id for t in self.toggles()}:
            raise Unsupported(f"the {self.module} driver has no {toggle!r} toggle "
                              f"on this machine")
        return self._path(PLATFORM, toggle)

    @override
    def toggle(self, toggle: str) -> bool | None:
        return {"1": True, "0": False}.get(_read(self._toggle_path(toggle)))

    @override
    def set_toggle(self, toggle: str, on: bool) -> None:
        path = self._toggle_path(toggle)
        if on and toggle in EXCLUSIVE:
            other = next(t for t in EXCLUSIVE if t != toggle)
            if other in {t.id for t in self.toggles()} and self.toggle(other):
                raise MachineError(f"{toggle} and {other} can't both be on; "
                                   f"nothing was written")
        self._write(path, "1" if on else "0")
        if self.toggle(toggle) is not on:
            raise MachineError(f"{toggle} was written {int(on)} but doesn't read back so")

    # -- charge_modes --------------------------------------------------------

    def _charge_types(self) -> tuple[list[str], str | None]:
        self._require("charge_modes")
        tokens, active = [], None
        for tok in (_read(self._path(BATTERY, "charge_types")) or "").split():
            if tok.startswith("["):
                tok = active = tok.strip("[]")
            tokens.append(tok)
        return tokens, active

    @staticmethod
    def _mode(token: str) -> ChargeMode:
        return CHARGE_MODES.get(token) or ChargeMode(token.lower(), token.replace("_", " "))

    @override
    def charge_modes(self) -> list[ChargeMode]:
        return [self._mode(t) for t in self._charge_types()[0]]

    @override
    def current_charge_mode(self) -> str | None:
        active = self._charge_types()[1]
        return self._mode(active).id if active else None

    @override
    def set_charge_mode(self, mode: str) -> None:
        tokens, _ = self._charge_types()
        token = next((t for t in tokens if self._mode(t).id == mode), None)
        if token is None:
            raise MachineError(f"no charge mode {mode!r} here; nothing was written")
        self._write(self._path(BATTERY, "charge_types"), token)
        if self.current_charge_mode() != mode:
            raise MachineError(f"charge mode {mode!r} was written but doesn't read back")

    # -- charge_limit --------------------------------------------------------

    @override
    def charge_limit(self) -> int | None:
        self._require("charge_limit")
        v = _read(self._path(BATTERY, "charge_control_end_threshold"))
        return int(v) if v and v.isdigit() else None

    @override
    def set_charge_limit(self, percent: int) -> None:
        self._require("charge_limit")
        if not 1 <= int(percent) <= 100:
            raise MachineError(f"a charge limit is 1-100 %, not {percent}; nothing was written")
        self._write(self._path(BATTERY, "charge_control_end_threshold"), str(int(percent)))

    # -- the GPU's cTGP offset -------------------------------------------------
    # Not a capability of its own: a variant whose gpu_power is `via: driver`
    # describes the range, and its class sets it through these.

    def ctgp_offset(self) -> int | None:
        """The watts on top of the GPU's base, or None without the file
        (the driver unbound, or the machine's file not claiming the flag)."""
        v = _read(self._path(PLATFORM, CTGP_OFFSET)) if self.bound() else None
        return int(v) if v and v.isdigit() else None

    def set_ctgp_offset(self, watts: int) -> None:
        if not self.bound():
            raise MachineError(f"needs the {self.module} driver, which isn't bound; "
                               f"nothing was written")
        self._write(self._path(PLATFORM, CTGP_OFFSET), str(int(watts)))
        if self.ctgp_offset() != watts:
            raise MachineError(f"{CTGP_OFFSET} was written {watts} but doesn't read back so")

    # -- sensors -------------------------------------------------------------

    def _hwmon(self) -> str | None:
        # The index is probe order; the name is the driver's.
        for d in sorted(glob.glob(self._path(HWMON, "hwmon*"))):
            if _read(os.path.join(d, "name")) == HWMON_NAME:
                return d
        return None

    @override
    def sensors(self) -> list[Reading]:
        self._require("sensors")
        h = self._hwmon()
        out = []
        for s in SENSORS:
            raw = _read(os.path.join(h, s.path))
            if raw is None and not os.path.exists(os.path.join(h, s.path)):
                continue                         # the descriptor doesn't claim it
            label = _read(os.path.join(h, f"{s.stem}_label")) or s.id
            try:
                value = int(raw) / s.scale if s.scale > 1 else int(raw)
            except (TypeError, ValueError):
                value = None
            out.append(Reading(s.id, label, s.unit, value))
        return out

    # -- beyond the capabilities ---------------------------------------------

    @override
    def profile_button(self) -> InputKey | None:
        return PROFILE_BUTTON

    @override
    def health(self) -> list[HealthCheck]:
        """Is the EC accepting host control? With the bit clear, every write
        reads as accepted and nothing takes effect, and nothing else shows
        it. Needs root and acpi_call; without them it's not asked."""
        if not self.bound() or os.geteuid() != 0:
            return []
        from vendors.chassis.uniwill.ec import Transport
        if not Transport.available()[0]:
            return []
        try:
            live = bool(Transport().read(HOST_CONTROL) & HOST_CONTROL_BIT)
        except Exception:                   # noqa: BLE001 -- a check, never fatal
            return []
        return [HealthCheck(
            "EC accepting host control", live,
            f"0x{HOST_CONTROL:04X} bit 0 {'set' if live else 'CLEAR'}",
            None if live else
            "The EC is ignoring everything this app writes: writes are accepted "
            f"and silently discarded. The {self.module} driver sets this bit when "
            "it loads and clears it when it unloads, so a module reload restores it.",
            reload_fixes=not live, needs_root=True)]
