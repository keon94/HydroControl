# SPDX-License-Identifier: MIT
"""Which HYDROC-16 this is, and what it is safe to do on it.

Two generations share the chassis name, the ITE EC and the Uniwill ACPI
interface (`\\_SB.INOU.ECRR`/`ECRW` are byte-for-byte the same methods), and
that resemblance is exactly the trap. Every EC write in this project was
measured on the G1 (Intel, EC PROJECT_ID 0x19). The G2 (AMD, PROJECT_ID 0x1A)
moves things that look identical: 0x0786 is the TCC offset on the G1 and a fan
PWM default on the G2 -- writing a TCC value there has been reported to pin
the G2 at 20 W. "Same register map" is a hypothesis per register, never a
default.

So a model carries two things:

* `features` -- the controls this code may *operate* on that model. A feature
  is added for the G2 only once it has been measured on one.
* `ec_writable` -- the EC registers `EC.write()` will touch at all. None means
  unrestricted (the G1, where everything here was validated). A frozenset is
  an allow-list, and an empty one makes the EC read-only. This is the
  backstop: a code path that forgets to check `features` still cannot write
  an unverified register.

Identification uses two independent sources and refuses to guess between them:
DMI (strings a firmware flash can blank) and the EC's own PROJECT_ID at 0x0740
(which it cannot). If they disagree, nothing is written.
"""
from __future__ import annotations

import dataclasses
import os
import re
from dataclasses import dataclass

DMI = "/sys/class/dmi/id"
REG_PROJECT_ID = 0x0740


@dataclass(frozen=True)
class Model:
    key: str                         # "g1", "g2", "unknown"
    name: str                        # for people
    project_id: int | None           # EC 0x0740
    cpu: str | None                  # "intel" / "amd"
    gpu_mode: str | None             # firmware GPU-mode layout, see gpumode.py
    features: frozenset = frozenset()
    ec_writable: frozenset | None = frozenset()
    source: str = ""                 # how it was identified, for people
    why: str = ""                    # set when identification failed

    def allows(self, feature: str) -> bool:
        return feature in self.features

    def may_write_ec(self, addr: int) -> bool:
        return self.ec_writable is None or addr in self.ec_writable

    def summary(self) -> dict:
        return {"key": self.key, "name": self.name,
                "project_id": self.project_id, "cpu": self.cpu,
                "features": sorted(self.features),
                "ec_writes": ("all" if self.ec_writable is None
                              else "none" if not self.ec_writable
                              else [f"0x{a:04X}" for a in sorted(self.ec_writable)]),
                "source": self.source, "why": self.why}


# Controls gated per model. The driver-backed ones (charge type, platform
# toggles, cTGP) are not listed: uniwill-laptop decides those from its own DMI
# table, and a file it does not expose is simply absent.
EC_FEATURES = frozenset({
    "native_mode",       # 0x0751 mode (+ 0x07C6/fan tables on the G1)
    "fan_boost",         # 0x0751 bit 6
    "custom_profile",    # 0x0727 bit 6
    "power_limits",      # 0x0783..0x0785
    "tcc_offset",        # 0x0786 -- Intel TCC on the G1 only
    "fan_curve",         # 0x0F00.. tables + 0x07C6 enable
    "rgb_reactive",      # 0x0741 bit 3
})

G1 = Model(
    key="g1", name="HYDROC-16 G1", project_id=0x19, cpu="intel",
    gpu_mode="uniwill",
    features=EC_FEATURES | {"gpu_mode"},
    ec_writable=None)

# One EC register is writable, and each entry here is a measurement:
#
#   gpu_mode     Its own layout (gpumode.G2), not an EC control: the BIOS
#                acts on the NVRAM byte alone and rewrites the EC mirror at
#                0x072A itself at POST (measured 2026-12-15: NVRAM-only write
#                dGPU -> Hybrid, EC left at 0x01, rebooted into Hybrid with
#                0x072A = 0x00). No EC write.
#   native_mode  0x0751, one write per mode (nativemode.G2; measured
#                2026-12-15: the firmware followed each of 0x20, 0xA0, 0x30
#                exactly as on a button press, and the modes hold 45 / 85 /
#                145 W). Fan boost, bit 6 of the same register, is not
#                measured and stays off.
G2 = Model(
    key="g2", name="HYDROC-16 G2", project_id=0x1A, cpu="amd",
    gpu_mode="oem_magic",
    features=frozenset({"gpu_mode", "native_mode"}),
    ec_writable=frozenset({0x0751}))

UNKNOWN = Model(key="unknown", name="unidentified machine", project_id=None,
                cpu=None, gpu_mode=None)

MODELS = (G1, G2)
BY_PROJECT_ID = {m.project_id: m for m in MODELS}


def _first_line(path: str) -> str:
    try:
        with open(path) as fh:
            return fh.readline().strip()
    except OSError:
        return ""


def vendor_ok(vendor: str) -> bool:
    """Eluktronics by the first word of sys_vendor, case-blind -- so
    "Eluktronics Inc." but not "EluktronicsX". The installer asks this too."""
    words = vendor.upper().split()
    return bool(words) and words[0] == "ELUKTRONICS"


def from_dmi(dmi_dir: str = DMI, read=None) -> tuple[Model | None, str]:
    """The generation DMI claims, or None. Returns (model, description).

    `read(field)` overrides how a field is read (the doctor's own reader,
    which its tests replace).

    The vendor string differs by generation ("ELUKTRONICS" on the G1, "Eluktronics
    Inc." on the G2), so it is matched on its first word, case-blind. Board
    name alone cannot tell the generations apart: it is plain "HYDROC-16" on
    the G2, and Prema Mod rewrites it on the G1.
    """
    if read is None:
        def read(field):
            return _first_line(os.path.join(dmi_dir, field))
    vendor = read("sys_vendor")
    ids = {f: read(f) for f in ("board_name", "product_name", "product_sku")}
    shown = f"{vendor or '?'} / " + " / ".join(v for v in ids.values() if v)
    if not vendor_ok(vendor):
        return None, shown
    if not any(v.upper().startswith("HYDROC-16") for v in ids.values()):
        return None, shown
    gens = set()
    for v in ids.values():
        if not v.upper().startswith("HYDROC-16"):
            continue
        m = re.search(r"\bG(\d+)\b", v.upper())
        if m:
            gens.add(m.group(1))
        elif "PREMAMOD" in v.upper():
            gens.add("1")                 # Prema's board string: G1 only
    if gens == {"1"}:
        return G1, shown
    if gens == {"2"}:
        return G2, shown
    return None, shown                     # no generation, or both


def from_ec(ec) -> tuple[Model | None, int | None]:
    """The generation the EC reports at 0x0740, or None. Read-only."""
    try:
        pid = ec.read(REG_PROJECT_ID)
    except Exception:                      # noqa: BLE001 -- unreadable is "unknown"
        return None, None
    return BY_PROJECT_ID.get(pid), pid


def detect(dmi_dir: str = DMI, ec=None) -> Model:
    """Identify the machine. Pass `ec` (anything with read()) to consult 0x0740.

    Agreement, or one source with the other silent, identifies the model.
    Disagreement, or an EC reporting a project this code has never seen, is
    UNKNOWN -- and UNKNOWN writes nothing to the EC.
    """
    by_dmi, shown = from_dmi(dmi_dir)
    by_ec, pid = from_ec(ec) if ec is not None else (None, None)
    pid_s = f"0x{pid:02X}" if pid is not None else None

    if pid is not None and by_ec is None:
        return dataclasses.replace(
            UNKNOWN, project_id=pid, source=f"DMI {shown}",
            why=f"EC PROJECT_ID {pid_s} is not a known HYDROC-16")
    if by_dmi and by_ec and by_dmi is not by_ec:
        return dataclasses.replace(
            UNKNOWN, project_id=pid, source=f"DMI {shown}",
            why=f"DMI says {by_dmi.name} but EC PROJECT_ID {pid_s} "
                f"is {by_ec.name}")
    if by_dmi and by_ec:
        return dataclasses.replace(by_dmi,
                                   source=f"DMI and EC PROJECT_ID {pid_s}")
    if by_dmi:
        return dataclasses.replace(by_dmi, source=f"DMI ({shown}); EC not read")
    if by_ec:
        return dataclasses.replace(by_ec, source=f"EC PROJECT_ID {pid_s}; "
                                                 f"DMI unidentified ({shown})")
    return dataclasses.replace(UNKNOWN, source=f"DMI {shown}",
                               why="neither DMI nor the EC identifies a HYDROC-16")


# -- the process-wide answer -------------------------------------------------

_current: Model | None = None
_pinned: Model | None = None


def current() -> Model:
    """This machine's model, detected once per process.

    Consults the EC when it is reachable (root, acpi_call loaded). An answer
    reached without the EC is not cached while DMI alone cannot identify the
    machine, so a daemon that started before acpi_call loaded still gets to
    ask the EC later.
    """
    global _current
    if _pinned is not None:
        return _pinned
    if _current is not None:
        return _current
    from .ec import EC
    ec_ok, _ = EC.available()
    m = detect(ec=EC() if ec_ok else None)
    if ec_ok or m.key != "unknown":
        _current = m
    return m


def pin(m: Model | None) -> None:
    """Fix the answer for this process -- for the test suite, which must not
    depend on the machine it runs on. None returns to detection."""
    global _pinned, _current
    _pinned, _current = m, None
