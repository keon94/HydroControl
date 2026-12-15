# SPDX-License-Identifier: MIT
"""Firmware GPU mode — read, and optionally set.

One byte mirrored in two EFI variables, applied by the BIOS at POST
(DESIGN.md §7.7). The BIOS applies it at POST, so a reboot is required however
it is set -- including from Windows, where Control Center writes these same
variables. (SSDT13's NVIDIA display switch, MXDM / DPMF, is a separate thing:
Advanced Optimus under Windows, and nothing NVIDIA's Linux driver acts on.)

    mode        UniWillVariable[0x62]   TpvSetup[0x01]
    igpu                         0x01             0x01
    dgpu                         0x02             0x02
    dynamic                      0x04             0x04

All three values were captured from the firmware's own writes. This module never
invents one, and refuses to interpret or overwrite anything else.

The HYDROC-16 G2 (AMD) keeps the same byte in a different variable, with a
different encoding, behind a gate (see `G2` below):

    mode        OemMagicVariable[0x62]
    dynamic                       0x00     ("Hybrid" in the vendor's tools)
    dgpu                          0x01
    igpu                          0x02

OemMagicVariable has the same GUID and the same 180-byte length as the G1's
UniWillVariable. Its firmware only keeps a write when the one-byte
OemMagicDoor variable is written 0x01 immediately before. Both facts come
from the Windows tool proven on this machine (Uniwill Control Utility). That
tool also writes the EC's mirror of the mode at 0x072A; this code does not.
Measured on a G2 (2026-12-15): writing the NVRAM byte alone, dGPU -> Hybrid,
with 0x072A left at dGPU, booted into Hybrid, and the BIOS had rewritten
0x072A to match. A BIOS-menu switch changes both copies.

**This is the only write in the project without the power-cycle backstop.**
Everywhere else, settings live in volatile EC RAM and a full power cycle restores
factory defaults. EFI variables are non-volatile. Mitigating: there is no
checksum over UniWillVariable (its trailing byte is identical across all three
captured modes, so the one byte moves alone), and the BIOS menu can always set
the mode back. set_mode() therefore requires an explicit confirm= rather than
being reachable by an accidental call.
"""

from __future__ import annotations

import glob
import os
import subprocess
from dataclasses import dataclass, field

from . import model

EFIVARS = "/sys/firmware/efi/efivars"

# name -> (byte offset into the DATA, expected data length)
VARS = {
    "UniWillVariable-9f33f85c-13ca-4fd1-9c4a-96217722c593": (0x62, 180),
    "TpvSetup-1c3483d5-1e7e-4450-9806-dede002c974b":        (0x01, 11),
}
MODES = {"igpu": 0x01, "dgpu": 0x02, "dynamic": 0x04}
MODE_NAMES = {v: k for k, v in MODES.items()}

LABELS = {
    "igpu":    "iGPU only",
    "dgpu":    "dGPU only",
    "dynamic": "Dynamic",
}
NOTES = {
    "igpu":    "Discrete GPU powered down. Longest battery life. "
               "External displays stop working — they are wired to the dGPU.",
    "dgpu":    "Panel driven by the RTX. The Intel GPU leaves the PCI bus "
               "entirely: no PRIME, no Intel VAAPI, and worse battery.",
    "dynamic": "Both GPUs. Panel on Intel, RTX renders on demand, external "
               "displays work. The default, and the best balance.",
}
# What each mode should look like once it has actually been applied.
EXPECT = {"igpu": (True, False), "dgpu": (False, True), "dynamic": (True, True)}

IGPU_PCI, DGPU_PCI = "0000:00:02.0", "0000:01:00.0"

OEM_GUID = "9f33f85c-13ca-4fd1-9c4a-96217722c593"
PCI = "/sys/bus/pci/devices"
VENDOR_IDS = {"intel": "0x8086", "amd": "0x1002", "nvidia": "0x10de"}


@dataclass(frozen=True)
class Layout:
    """Where one generation keeps its GPU mode, and how it spells it."""
    key: str
    vars: dict                       # name -> (offset into data, data length)
    modes: dict                      # mode -> stored byte
    labels: dict
    notes: dict
    expect: dict                     # mode -> (iGPU on bus, dGPU on bus) or None
    panel: dict = field(default_factory=dict)   # mode -> vendor driving eDP
    door: str | None = None          # written 0x01 just before the variables
    igpu_vendor: str | None = None   # None: find GPUs by PCI address instead
    recovery: str = ""
    names: dict = field(default_factory=dict)   # mode byte -> mode
    # Modes this build will write; None = all. A mode the BIOS menu cannot set
    # is left out: the BIOS is the way back, and it must be able to reach
    # every mode that is written. Such a mode is still read and shown.
    writable_modes: frozenset | None = None

    def may_write(self, mode: str) -> bool:
        return mode in self.modes and (self.writable_modes is None
                                       or mode in self.writable_modes)


def _layout_names(modes):
    return {v: k for k, v in modes.items()}

# How to undo a mode change from outside Linux. This is shown with every write,
# not filed in the README, because the moment it is needed is the moment the
# machine will not boot far enough to read a README.
RECOVERY = ("If the desktop does not come back after the reboot: enter the BIOS "
            "setup at power-on and set the graphics mode back there. The BIOS "
            "writes the same two variables and does not need Linux to run.")

G1 = Layout(key="uniwill", vars=VARS, modes=MODES, labels=LABELS,
            notes=NOTES, expect=EXPECT, recovery=RECOVERY, names=MODE_NAMES)

G2 = Layout(
    key="oem_magic",
    vars={f"OemMagicVariable-{OEM_GUID}": (0x62, 180)},
    modes={"dynamic": 0x00, "dgpu": 0x01, "igpu": 0x02},
    labels={"igpu": "iGPU only", "dgpu": "dGPU only", "dynamic": "Hybrid"},
    notes={
        "igpu":    "Discrete GPU powered down. Longest battery life. "
                   "Outputs wired to the RTX (the HDMI port) stop working. "
                   "Not switchable here: the BIOS menu has no such setting.",
        "dgpu":    "Panel driven by the RTX directly. Best for games, worst "
                   "for battery.",
        "dynamic": "Both GPUs. Panel on the Radeon, RTX renders on demand. "
                   "The default, and the best balance.",
    },
    # Both GPUs stay on the bus in Hybrid *and* dGPU-only (measured
    # 2026-12-15), so presence cannot tell those two apart. Which GPU owns
    # the panel can: the DSDT routes panel events to the Radeon for 0 and 2
    # and to the RTX for 1, and in dGPU-only the RTX's eDP connector is the
    # connected one. iGPU-only has not been seen, so it is judged on the
    # panel alone.
    expect={"dynamic": None, "dgpu": None, "igpu": None},
    panel={"dynamic": "amd", "dgpu": "nvidia", "igpu": "amd"},
    door=f"OemMagicDoor-{OEM_GUID}",
    igpu_vendor="amd",
    recovery=("If the desktop does not come back after the reboot: enter the "
              "BIOS setup at power-on and set the graphics mode back there, "
              "or switch it from Windows with the vendor's tool."),
    names={0x00: "dynamic", 0x01: "dgpu", 0x02: "igpu"},
    # The G2 BIOS menu offers Hybrid and dGPU-only only. iGPU-only (byte 2)
    # is reachable from the vendor's Windows tool but has no BIOS setting to
    # come back from, so it is read here and never written.
    writable_modes=frozenset({"dynamic", "dgpu"}))

LAYOUTS = {"uniwill": G1, "oem_magic": G2}


def layout() -> Layout | None:
    """The layout for this machine's model, or None where it has none."""
    return LAYOUTS.get(model.current().gpu_mode)


# Places a system can be pinned to one specific GPU. Anything found here was
# almost certainly written for the mode the machine is in NOW, and stops being
# true the moment that GPU leaves the PCI bus.
XORG_CONFIGS = ["/etc/X11/xorg.conf"]
XORG_GLOB = "/etc/X11/xorg.conf.d/*.conf"
MODPROBE_GLOB = "/etc/modprobe.d/*.conf"
ENV_FILES = ["/etc/environment"]
ENV_GLOBS = ["/etc/environment.d/*.conf", "/etc/profile.d/*.sh"]
PIN_VARS = ("GBM_BACKEND", "__GLX_VENDOR_LIBRARY_NAME", "WLR_DRM_DEVICES",
            "AQ_DRM_DEVICES", "DRI_PRIME", "VK_ICD_FILENAMES")


def _reads(path: str) -> str:
    """A diagnosis must never be the reason a write is refused by accident."""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""


def xorg_pins_a_gpu() -> list[str]:
    """X configs naming a driver or a bus address.

    `BusID` is the dangerous one: EnvyControl writes BusID "PCI:1:0:0" into
    /etc/X11/xorg.conf, and that address has no device in iGPU-only mode.
    """
    hits = []
    for path in XORG_CONFIGS + sorted(glob.glob(XORG_GLOB)):
        low = _reads(path).lower()
        if 'driver "nvidia"' in low or "busid" in low:
            hits.append(path)
    return hits


def env_pins_a_gpu() -> list[tuple[str, str]]:
    """Environment files pinning the graphics stack to one vendor or card node."""
    hits = []
    for path in ENV_FILES + [f for g in ENV_GLOBS for f in sorted(glob.glob(g))]:
        for line in _reads(path).splitlines():
            stripped = line.strip()
            if stripped.startswith("#") or not stripped:
                continue
            for var in PIN_VARS:
                if var not in stripped:
                    continue
                # Only a value naming nvidia or a specific card node pins
                # anything; a conditional fallback to mesa does not.
                if "nvidia" in stripped.lower() or "/dev/dri" in stripped:
                    hits.append((path, stripped))
                break
    return hits


def modeset_forced() -> list[str]:
    """nvidia-drm modeset forced on, where the module may have no device."""
    hits = []
    cmdline = _reads("/proc/cmdline")
    if "nvidia-drm.modeset=1" in cmdline or "nvidia_drm.modeset=1" in cmdline:
        hits.append("/proc/cmdline")
    for path in sorted(glob.glob(MODPROBE_GLOB)):
        low = _reads(path).lower()
        if "nvidia-drm" in low and "modeset=1" in low:
            hits.append(path)
    return hits


def preflight(mode: str) -> list[dict]:
    """What could leave this machine without a desktop after the reboot.

    Only iGPU-only is checked, because it is the only mode that removes the GPU
    the running system was configured against. Reported on 2026-09-10: a switch
    to iGPU-only decrypted the root filesystem and then never started a session,
    recoverable only from the BIOS.

    Advisory, never a veto -- these are heuristics over other people's config
    files, and a false positive must not be able to block a legitimate change.
    """
    if mode != "igpu":
        return []

    risks = []
    igpu, _dgpu = topology()
    if not igpu:
        risks.append({
            "name": "the integrated GPU is not on the bus",
            "detail": "this machine is in dGPU-only mode, so the integrated "
                      "GPU is powered down and invisible. Nothing here can "
                      "confirm it works before the reboot that depends on it",
            "remedy": "switch to Dynamic first and reboot. If the desktop comes "
                      "up on the integrated GPU there, iGPU-only is a much "
                      "smaller step"})

    xorg = xorg_pins_a_gpu()
    if xorg:
        risks.append({
            "name": "an X config pins a specific GPU",
            "detail": ", ".join(xorg) + " names a driver or a PCI bus address. "
                      "EnvyControl writes BusID \"PCI:1:0:0\" here, and that "
                      "address has no device once the discrete GPU is gone",
            "remedy": "move it aside (sudo mv /etc/X11/xorg.conf "
                      "/etc/X11/xorg.conf.bak) before rebooting"})

    env = env_pins_a_gpu()
    if env:
        risks.append({
            "name": "the environment pins the graphics stack",
            "detail": "; ".join(f"{p}: {line}" for p, line in env[:3]),
            "remedy": "these name a vendor or a card node that will not exist "
                      "after the switch. Comment them out first"})

    forced = modeset_forced()
    if forced:
        risks.append({
            "name": "nvidia-drm modeset is forced on",
            "detail": ", ".join(forced) + " sets nvidia-drm modeset=1. The "
                      "module will have no device to bind to. Harmless by "
                      "itself, but it is part of the early-KMS path that draws "
                      "the boot splash and any disk passphrase prompt",
            "remedy": "no action needed if the rest of this list is clear; "
                      "worth removing if the screen stays black at boot"})
    return risks


class GpuModeError(RuntimeError):
    """Raised instead of writing something we cannot vouch for."""


def _path(name: str) -> str:
    return os.path.join(EFIVARS, name)


def available(lay: Layout | None = None) -> bool:
    """False on any machine without these variables -- do not offer the UI."""
    lay = lay or layout()
    return (lay is not None and os.path.isdir(EFIVARS)
            and all(os.path.exists(_path(n)) for n in lay.vars))


def _read(name: str) -> tuple[int, bytes]:
    with open(_path(name), "rb") as fh:
        raw = fh.read()
    if len(raw) < 5:
        raise GpuModeError(f"{name}: only {len(raw)} bytes")
    return int.from_bytes(raw[:4], "little"), raw[4:]


def _write(name: str, attrs: int, data: bytes) -> None:
    """Attributes and data must reach the kernel in ONE write -- efivarfs
    rejects a partial one -- and the immutable flag has to come off first."""
    path = _path(name)
    subprocess.run(["chattr", "-i", path], capture_output=True)
    buf = attrs.to_bytes(4, "little") + data
    fd = os.open(path, os.O_WRONLY)
    try:
        n = os.write(fd, buf)
    finally:
        os.close(fd)
    if n != len(buf):
        raise GpuModeError(f"{name}: short write ({n}/{len(buf)})")


def _current(lay: Layout | None = None) -> dict[str, tuple[int, int, bytes]]:
    lay = lay or layout()
    out = {}
    for name, (off, size) in lay.vars.items():
        attrs, data = _read(name)
        if len(data) != size:
            raise GpuModeError(
                f"{name}: expected {size} data bytes, got {len(data)} -- refusing "
                "to touch a structure this build does not recognise")
        out[name] = (data[off], attrs, data)
    return out


def _gpus_by_vendor() -> set[str]:
    """Vendors of the display controllers (PCI class 0x03) on the bus."""
    found = set()
    for dev in glob.glob(os.path.join(PCI, "*")):
        if _reads(os.path.join(dev, "class")).strip().startswith("0x03"):
            found.add(_reads(os.path.join(dev, "vendor")).strip().lower())
    return found


DRM = "/sys/class/drm"


def panel_vendor() -> str | None:
    """Which GPU drives the built-in panel: "amd", "nvidia", "intel", or
    None when no eDP connector reports connected (driver not loaded)."""
    names = {v: k for k, v in VENDOR_IDS.items()}
    owners = set()
    for conn in glob.glob(os.path.join(DRM, "card*-eDP-*")):
        if _reads(os.path.join(conn, "status")).strip() != "connected":
            continue
        # connector -> its card -> the card's PCI device
        vid = _reads(os.path.join(conn, "device", "device",
                                  "vendor")).strip().lower()
        owners.add(names.get(vid))
    return owners.pop() if len(owners) == 1 else None


def topology() -> tuple[bool, bool]:
    """(iGPU present, dGPU present) as the kernel sees it right now.

    The G1 by address, as measured there. On the G2 by vendor: its iGPU sits
    behind the dGPU's bus numbers (07:00.0 in Hybrid), and an address that
    moves when the mux removes a device is not one to test for.
    """
    lay = layout()
    if lay is None or lay.igpu_vendor is None:
        return (os.path.exists(f"{PCI}/{IGPU_PCI}"),
                os.path.exists(f"{PCI}/{DGPU_PCI}"))
    vendors = _gpus_by_vendor()
    return (VENDOR_IDS[lay.igpu_vendor] in vendors,
            VENDOR_IDS["nvidia"] in vendors)


def status() -> dict:
    """Never raises. The UI needs a reading even when the answer is 'unknown'."""
    lay = layout()
    if not available(lay):
        return {"supported": False}
    m = model.current()
    writable = m.allows("gpu_mode")
    base = {"supported": True, "layout": lay.key, "writable": writable}
    if not writable:
        base["why_read_only"] = (
            f"switching is not yet verified on the {m.name}; set the mode in "
            f"the BIOS or the vendor's tool")
    try:
        cur = _current(lay)
    except (OSError, GpuModeError) as e:
        return {**base, "mode": None, "error": str(e)}

    vals = {b for b, _, _ in cur.values()}
    igpu, dgpu = topology()
    def _risks(k):
        try:
            return preflight(k)
        except Exception:                            # noqa: BLE001
            return []                                # never break the reading

    out = {**base, "igpu_present": igpu, "dgpu_present": dgpu,
           "recovery": lay.recovery,
           "modes": [{"id": k, "label": lay.labels[k], "note": lay.notes[k],
                      "risks": _risks(k)}
                     for k in ("dynamic", "dgpu", "igpu") if lay.may_write(k)]}

    if len(vals) != 1:
        out["mode"] = None
        out["error"] = ("the two firmware variables disagree; set the mode once "
                        "in the BIOS to resynchronise")
        return out
    byte = vals.pop()
    if byte not in lay.names:
        out["mode"] = None
        out["error"] = (f"stored value 0x{byte:02X} is not one this build knows; "
                        "refusing to interpret it")
        return out

    mode = lay.names[byte]
    out["mode"] = mode
    if not any(x["id"] == mode for x in out["modes"]):
        # Set from elsewhere (iGPU-only from Windows on a G2): show it as
        # current, offer it as no target -- picking the current mode is a no-op.
        out["modes"].append({"id": mode, "label": lay.labels[mode],
                             "note": lay.notes[mode], "risks": []})
    out["label"] = lay.labels[mode]
    out["note"] = lay.notes[mode]
    # Stored mode versus what is actually on the bus. They differ exactly when a
    # change has been written but not yet applied, which is a normal state worth
    # naming rather than a fault. None where the expected bus is not known.
    want = lay.expect.get(mode)
    if want is not None:
        out["reboot_pending"] = (igpu, dgpu) != want
    elif mode in lay.panel:
        owner = panel_vendor()
        out["panel_gpu"] = owner
        out["reboot_pending"] = (None if owner is None
                                 else owner != lay.panel[mode])
    else:
        out["reboot_pending"] = None
    return out


def set_mode(mode: str, confirm: bool = False,
             acknowledge_risks: bool = False) -> dict:
    """Write both variables. Takes effect at the next boot, not now.

    Two gates, for two different mistakes. `confirm` stops an accidental call
    reaching non-volatile firmware at all. `acknowledge_risks` stops a
    *deliberate* call going through when preflight() has found something that
    will plausibly leave this machine without a desktop -- because that failure
    appears one reboot later, with no way back except the BIOS.
    """
    if not confirm:
        raise GpuModeError("set_mode requires confirm=True: this writes "
                           "non-volatile firmware state and a power cycle will "
                           "not undo it")
    lay = layout()
    if not available(lay):
        raise GpuModeError("this machine has no GPU mode variables")
    if mode not in lay.modes:
        raise GpuModeError(f"unknown mode {mode!r}")
    if not lay.may_write(mode):
        raise GpuModeError(
            f"{lay.labels[mode]} is not offered on this model: the BIOS menu "
            "cannot set it, so the BIOS could not undo it. Nothing was written")
    m = model.current()
    if not m.allows("gpu_mode"):
        raise GpuModeError(
            f"switching the GPU mode is not yet verified on the {m.name}; "
            f"nothing was written. Set it in the BIOS or the vendor's tool")
    if lay.door is not None and not os.path.exists(_path(lay.door)):
        # Never created: fabricating a firmware variable is how a board is
        # bricked, and firmware without the door is not one this was
        # described for.
        raise GpuModeError(f"{lay.door.split('-')[0]} is missing; refusing to "
                           "write the GPU mode on firmware that lacks it")

    target = lay.modes[mode]
    cur = _current(lay)
    vals = {b for b, _, _ in cur.values()}
    if len(vals) != 1:
        raise GpuModeError("the two firmware variables disagree; resynchronise "
                           "in the BIOS before writing")
    now = vals.pop()
    if now not in lay.names:
        raise GpuModeError(f"current value 0x{now:02X} is not a known mode; "
                           "refusing to overwrite a structure this build cannot "
                           "interpret")
    if now == target:
        return {"ok": True, "changed": False, "mode": mode,
                "message": f"already {lay.labels[mode]}"}

    # Only now, with the firmware structure understood and a real change to
    # make. Ordering matters: "these variables disagree" is a more fundamental
    # refusal than "this might not boot", and must be reported as itself.
    risks = preflight(mode)
    if risks and not acknowledge_risks:
        raise GpuModeError(
            f"refusing to write {lay.labels[mode]} without acknowledge_risks=True. "
            + " ".join(f"{r['name']}: {r['detail']}." for r in risks)
            + " " + lay.recovery)

    if lay.door is not None:
        _unlock(lay.door)
    for name, (_, attrs, data) in cur.items():
        buf = bytearray(data)
        buf[lay.vars[name][0]] = target
        _write(name, attrs, bytes(buf))

    after = _current(lay)
    bad = [n for n, (b, _, _) in after.items() if b != target]
    if bad:
        raise GpuModeError(
            "not every firmware variable took the new value ("
            + ", ".join(n.split("-")[0] for n in bad)
            + "). Set the mode in the BIOS to resynchronise.")

    return {"ok": True, "changed": True, "mode": mode, "was": lay.names[now],
            "message": f"{lay.labels[mode]} will take effect after a reboot",
            "recovery": lay.recovery}


def _unlock(door: str) -> None:
    """Write the door its one byte, 0x01, keeping its attributes.

    The firmware may consume the door as it unlocks, so what it reads
    afterwards is not checked -- only that the write itself landed. A door
    that cannot be written stops everything: the mode is never written blind.
    """
    try:
        attrs, _ = _read(door)
        _write(door, attrs, b"\x01")
    except (OSError, GpuModeError) as e:
        raise GpuModeError(f"could not unlock {door.split('-')[0]} ({e}); "
                           "nothing was written") from e
