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
from dataclasses import dataclass
from typing import Mapping

from vendors.protocols import (ChargeMode, DriverAdapter, MachineError, Reading,
                               Toggle, Unsupported)

# -- the machine files ---------------------------------------------------------

FEATURE_PREFIX = "UNIWILL_FEATURE_"

_COMMENT = re.compile(r"/\*.*?\*/|//[^\n]*", re.S)
_CALL = re.compile(
    r'^UNIWILL_MACHINE\(\s*(?P<id>[A-Za-z_][A-Za-z0-9_]*)\s*,'
    r'\s*"(?P<ident>[^"\\]*)"\s*,'
    r'\s*MATCH\((?P<matches>[^()]*(?:\([^()]*\)[^()]*)*)\)\s*,'   # one level of (...)
    r'(?P<flags>[^()]+)\)$', re.S)
_MATCH = re.compile(r'(DMI_MATCH|DMI_EXACT_MATCH)\(\s*DMI_([A-Z_]+)\s*,\s*"([^"\\]*)"\s*\)')


@dataclass(frozen=True)
class DmiMatch:
    field: str                       # the /sys/class/dmi/id name: sys_vendor
    exact: bool                      # DMI_EXACT_MATCH; else a substring
    value: str

    def accepts(self, s: str) -> bool:
        return s == self.value if self.exact else self.value in s


@dataclass(frozen=True)
class MachineFile:
    id: str
    ident: str
    matches: tuple[DmiMatch, ...]
    flags: frozenset[str]            # lower case, prefix dropped: fn_lock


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
             register_sets: list[tuple[str, Mapping]], where: str) -> list[str]:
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
    for label, registers in register_sets:
        for a, name in sorted(_rw_bytes(registers).items()):
            if a in taken:
                out.append(f"{where}: {label}registers/{name} is rw, but 0x{a:04X} is "
                           f"written by {taken[a]}; drop the flag, or make it ro")
    return out


# -- the adapter ---------------------------------------------------------------

PLATFORM = "sys/bus/platform/devices/INOU0000:00"
BATTERY = "sys/class/power_supply/BAT0"
HWMON = "sys/class/hwmon"

# The platform attributes, as toggles. The ids are the attribute names, which
# saved profiles already use. The driver creates each only when the machine's
# descriptor claims its flag, so what exists is what this machine has.
TOGGLES = (
    Toggle("fn_lock", "Fn lock", "The top row acts as F1-F12 without Fn."),
    Toggle("super_key_enable", "Super key", "The Super (Windows) key works."),
    Toggle("touchpad_toggle_enable", "Touchpad toggle key",
           "The key that turns the touchpad off works."),
    Toggle("ac_auto_boot", "Boot on AC", "The machine starts when power is plugged in."),
    Toggle("usb_powershare_high", "USB power share",
           "USB ports charge devices while the machine is off."),
)

# The kernel's charge_types tokens, as Control Center names them. From
# tuxedo-drivers: EC 0 = high capacity, 1 = balanced, 2 = stationary. The
# kernel's names mislead: Long_Life is "Balanced", not "Long haul".
CHARGE_MODES = {
    "Standard": ChargeMode("long_haul", "Long haul", "Charges to full capacity."),
    "Long_Life": ChargeMode("balanced", "Balanced", "Stops short of full, for battery life."),
    "Trickle": ChargeMode("stationary", "Stationary", "For a machine that stays plugged in."),
}

SENSORS = (("cpu_temp", "temp1", "°C", 1000), ("gpu_temp", "temp2", "°C", 1000),
           ("fan1", "fan1", "RPM", 1), ("fan2", "fan2", "RPM", 1))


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

    def _path(self, *parts: str) -> str:
        return os.path.join(self.root, *parts)

    def bound(self) -> bool:
        # INOU0000:00 is ACPI's, there with or without a driver; the
        # `driver` link is the binding.
        return os.path.islink(self._path(PLATFORM, "driver"))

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

    def _write(self, path: str, value: str) -> None:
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

    def toggle(self, toggle: str) -> bool | None:
        return {"1": True, "0": False}.get(_read(self._toggle_path(toggle)))

    def set_toggle(self, toggle: str, on: bool) -> None:
        self._write(self._toggle_path(toggle), "1" if on else "0")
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

    def charge_modes(self) -> list[ChargeMode]:
        return [self._mode(t) for t in self._charge_types()[0]]

    def current_charge_mode(self) -> str | None:
        active = self._charge_types()[1]
        return self._mode(active).id if active else None

    def set_charge_mode(self, mode: str) -> None:
        tokens, _ = self._charge_types()
        token = next((t for t in tokens if self._mode(t).id == mode), None)
        if token is None:
            raise MachineError(f"no charge mode {mode!r} here; nothing was written")
        self._write(self._path(BATTERY, "charge_types"), token)
        if self.current_charge_mode() != mode:
            raise MachineError(f"charge mode {mode!r} was written but doesn't read back")

    # -- charge_limit --------------------------------------------------------

    def charge_limit(self) -> int | None:
        self._require("charge_limit")
        v = _read(self._path(BATTERY, "charge_control_end_threshold"))
        return int(v) if v and v.isdigit() else None

    def set_charge_limit(self, percent: int) -> None:
        self._require("charge_limit")
        if not 1 <= int(percent) <= 100:
            raise MachineError(f"a charge limit is 1-100 %, not {percent}; nothing was written")
        self._write(self._path(BATTERY, "charge_control_end_threshold"), str(int(percent)))

    # -- sensors -------------------------------------------------------------

    def _hwmon(self) -> str | None:
        # The index is probe order; the name is the driver's.
        for d in sorted(glob.glob(self._path(HWMON, "hwmon*"))):
            if _read(os.path.join(d, "name")) == "uniwill":
                return d
        return None

    def sensors(self) -> list[Reading]:
        self._require("sensors")
        h = self._hwmon()
        out = []
        for id, stem, unit, scale in SENSORS:
            raw = _read(os.path.join(h, f"{stem}_input"))
            if raw is None and not os.path.exists(os.path.join(h, f"{stem}_input")):
                continue                         # the descriptor doesn't claim it
            label = _read(os.path.join(h, f"{stem}_label")) or id
            try:
                value = int(raw) / scale if scale > 1 else int(raw)
            except (TypeError, ValueError):
                value = None
            out.append(Reading(id, label, unit, value))
        return out
