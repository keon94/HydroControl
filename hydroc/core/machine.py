# SPDX-License-Identifier: MIT
"""This machine, as vendors/ identifies it: the engine's one question about
hardware identity (docs/declarative-vendors.md, "The engine").

`current()` runs `loader.detect()` once and keeps the answer. The engine
then asks capabilities, never models:

    m = machine.get()
    if m is not None and m.supports("modes"):
        m.apply_mode("office")

`get()` is None whenever nothing may be written: config/ is broken, no
variant matches (a retired one among them: its data has no base_firmware), or the
class couldn't be built. `current().why` says which.
"""

from __future__ import annotations

import threading
import time

from vendors import loader
from vendors.models import Detected
from vendors.protocols import CAPABILITY_METHODS, MachineProtocol

from hydroc.core.models import DmiVerdict

# Until it's identified, ask again this often: a daemon that starts before
# acpi_call loads can't read the chassis yet, and DMI alone never decides.
RETRY_S = 30.0

_lock = threading.Lock()
_current: Detected | None = None
_checked_at = 0.0
_pinned: Detected | None = None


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


def pin(detected: Detected | MachineProtocol | None) -> None:
    """Fix the answer for this process, for tests that must not depend on
    the machine they run on. A bare machine object is wrapped; None returns
    to detection."""
    global _pinned, _current, _checked_at
    if isinstance(detected, MachineProtocol):
        detected = Detected(detected, None, "pinned by a test")
    _pinned, _current, _checked_at = detected, None, 0.0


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
    found = loader.dmi_candidates(config, dmi)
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


def legacy_summary() -> dict:
    """The `model` block the UI reads until step 6 replaces its banners:
    name, why, the engine features that are on, and whether the machine
    writes its EC at all ("none" when it's read-only)."""
    d = current()
    m = d.machine
    if m is None:
        return {"key": "unknown", "name": d.name, "features": [],
                "ec_writes": "none", "why": d.why}
    features = [f for f, cap in (("native_mode", "modes"), ("gpu_mode", "gpu_mode"))
                if m.supports(cap)]
    # The UI only asks whether this is "none" or a list: the machine's own
    # modes are the one EC write a machine makes today.
    return {"key": m.KEY.rsplit("/", 1)[-1], "name": d.name, "features": features,
            "ec_writes": ["modes"] if m.supports("modes") else "none", "why": ""}
