# SPDX-License-Identifier: MIT
"""This machine, as vendors/ identifies it: the engine's one question about
hardware identity (docs/declarative-vendors.md, "The engine").

`current()` runs `loader.detect()` once and keeps the answer. The engine
then asks capabilities, never models:

    m = machine.get()
    if m is not None and m.supports("modes"):
        m.apply_mode("office")

`get()` is None whenever nothing may be written: config/ is broken, no
variant matches (a refused one among them, like a retired model), or the
class couldn't be built. `current().why` says which.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from typing import TypeVar

from vendors import loader
from vendors.models import Detected, Peripherals
from vendors.protocols import (CAPABILITY_METHODS, DriverAdapter, MachineError,
                               MachineProtocol, Unsupported)

from engine.core.models import DmiVerdict

T = TypeVar("T")

# Until it's identified, ask again this often: a daemon that starts before
# acpi_call loads can't read the chassis yet, and DMI alone never decides.
RETRY_S = 30.0

_lock = threading.Lock()
_current: Detected | None = None
_checked_at = 0.0
_pinned: Detected | None = None
_driver: tuple[DriverAdapter | None] | None = None     # (adapter,), once looked up
_peripherals: Peripherals | None = None                # once looked up by DMI


def current() -> Detected:
    """This machine, detected once per process (retried while unidentified)."""
    global _current, _checked_at
    if _pinned is not None:
        return _pinned
    with _lock:
        stale = time.monotonic() - _checked_at >= RETRY_S
        if _current is None or (_current.machine is None and stale):
            _current = loader.detect()
            _checked_at = time.monotonic()
        return _current


def get() -> MachineProtocol | None:
    """The object to drive this machine with, or None: read-only."""
    return current().machine


def supports(capability: str) -> bool:
    m = get()
    return m is not None and m.supports(capability)


_READ_ERRORS = (MachineError, Unsupported, RuntimeError, OSError)


def read_capability(m: MachineProtocol | None, cap: str, read: Callable[[], T]
                    ) -> tuple[T | None, str | None]:
    """(what `read` returns, None) for a capability `m` has, or (None, why
    not): it lacks the capability, there's no machine, or the read failed."""
    if m is None or not m.supports(cap):
        return None, (m.unavailable(cap) if m is not None else "machine not identified")
    try:
        return read(), None
    except _READ_ERRORS as e:
        return None, str(e)


def driver() -> DriverAdapter | None:
    """The chassis's kernel driver, as its adapter, or None.

    The identified machine's when there is one. Otherwise the one config/
    names for these DMI strings: the doctor and the daemon still need to
    say "the driver isn't bound" on a machine that can't be identified
    *because* the driver isn't bound, or acpi_call isn't loaded yet."""
    global _driver
    m = get()
    if m is not None:
        return m.data.driver
    if _pinned is not None:
        return None
    if _driver is None:
        _driver = (_driver_by_dmi(),)
    return _driver[0]


def _driver_by_dmi() -> DriverAdapter | None:
    try:
        config = loader.load()
    except loader.ConfigError:
        return None
    found = loader.candidates(config, loader.read_dmi(loader.dmi_fields(config)),
                              loader.read_hardware())
    chassis = {v.chassis for v in found}
    if len(chassis) != 1:
        return None
    name = chassis.pop()
    return loader.driver_adapter(name, config.chassis[name])


def peripherals() -> Peripherals:
    """The devices this machine has besides its EC (keyboard, light bar,
    panel profile, dock), as config/ gives them.

    The identified machine's when there is one. Otherwise the one variant
    these DMI strings name, unless it's refused: the chin bar is restored
    at boot, which may be before acpi_call loads and the chassis can be
    read. Nothing at all for a machine config/ doesn't know."""
    global _peripherals
    m = get()
    if m is not None:
        return m.data.peripherals
    if _pinned is not None:
        return Peripherals()
    if _peripherals is None:
        _peripherals = _peripherals_by_dmi()
    return _peripherals


def _peripherals_by_dmi() -> Peripherals:
    try:
        config = loader.load()
    except loader.ConfigError:
        return Peripherals()
    found = loader.candidates(config, loader.read_dmi(loader.dmi_fields(config)),
                              loader.read_hardware())
    if len(found) != 1 or found[0].refused:
        return Peripherals()
    v = found[0]
    return loader.peripherals(v, config.chassis[v.chassis])


def pin(detected: Detected | MachineProtocol | None) -> None:
    """Fix the answer for this process, for tests that must not depend on
    the machine they run on. A bare machine object is wrapped; None returns
    to detection."""
    global _pinned, _current, _checked_at, _driver, _peripherals
    if isinstance(detected, MachineProtocol):
        detected = Detected(detected, None, "pinned by a test")
    _pinned, _current, _checked_at, _driver, _peripherals = detected, None, 0.0, None, None


UNIDENTIFIED = Detected(None, None, "pinned unidentified by a test")

# What the doctor and the installer show beside the name.
NAME_FIELDS = ("sys_vendor", "board_name", "product_name", "product_sku")


def by_dmi(dmi_dir: str = loader.DMI, config_dir: str = loader.CONFIG_DIR) -> DmiVerdict:
    """The variant config/ has for this machine's DMI strings, without the
    chassis reading that current() also needs: the installer runs before
    acpi_call is set up, and the doctor may not be root.

    So it's the weaker answer, and only ever used to stop early: a machine
    it passes is still identified properly before anything is written."""
    try:
        config = loader.load(config_dir)
    except loader.ConfigError as e:
        return DmiVerdict(None, "the machine data in config/ couldn't be loaded",
                          config_error=str(e))
    dmi = loader.read_dmi(sorted(set(loader.dmi_fields(config)) | set(NAME_FIELDS)),
                          dmi_dir)
    found = loader.candidates(config, dmi, loader.read_hardware())
    if not found:
        return DmiVerdict(None, "no machine in config/ has these DMI strings", dmi)
    if len(found) > 1:
        return DmiVerdict(None, "more than one machine in config/ has these DMI "
                                "strings: " + ", ".join(v.name for v in found), dmi)
    v = found[0]
    return DmiVerdict(v, v.refused or "DMI strings", dmi)


def summary() -> dict:
    """What /api/status reports: who this is, what it can do, and from where."""
    d = current()
    m = d.machine
    out = {"name": d.name, "key": m.KEY if m is not None else None,
           "identified": m is not None, "why": d.why, "error": d.error,
           "untested": d.variant.untested if d.variant is not None else None,
           "capabilities": {}, "unavailable": {}, "firmware": None}
    if m is None:
        return out
    for cap in CAPABILITY_METHODS:
        src = m.source(cap)
        if src is not None:
            out["capabilities"][cap] = src
        else:
            out["unavailable"][cap] = m.unavailable(cap)
    fw = m.firmware
    out["firmware"] = {"status": fw.status, "note": fw.note,
                       "ec": fw.running.ec if fw.running else None,
                       "bios": fw.running.bios if fw.running else None}
    return out


# The capabilities that write the machine's controls, as the model block
# lists them.
_CONTROLS = ("modes", "fan_boost", "fan_curve", "cpu_power", "cpu_temp_limit", "gpu_power")


def legacy_summary() -> dict:
    """The `model` block the UI's banners read (still open, see
    docs/declarative-vendors.md):
    name, why, the engine features that are on, and whether the machine
    writes its EC at all ("none" when it's read-only)."""
    d = current()
    m = d.machine
    if m is None:
        return {"key": "unknown", "name": d.name, "features": [],
                "ec_writes": "none", "why": d.why}
    features = [f for f, cap in (("native_mode", "modes"), ("gpu_mode", "gpu_mode"))
                if m.supports(cap)]
    # The UI only asks whether this is "none" or a list; a control the
    # machine doesn't write says so on its own page.
    writes = [cap for cap in _CONTROLS if m.supports(cap)]
    return {"key": m.KEY.rsplit("/", 1)[-1], "name": d.name, "features": features,
            "ec_writes": writes or "none", "why": ""}
