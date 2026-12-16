# SPDX-License-Identifier: MIT
"""Firmware GPU mode: the engine's half of it.

The mode is a byte in non-volatile firmware variables, applied by the BIOS
at POST; a reboot is needed however it's set. Where the byte lives, how it's
spelled and how the firmware lets it be written (the G2's OemMagicDoor) are
the machine's: its class reads and writes it (`gpu_modes()`,
`current_gpu_mode()`, `set_gpu_mode()`), from facts in config/.

What stays here is the operating system's side, which no machine class can
know:

  * preflight(): what could leave this install without a desktop after the
    reboot (an X config or environment pinned to one GPU);
  * topology() and panel_vendor(): what the kernel sees now, so status()
    can say a written mode is waiting for its reboot;
  * the two gates in set_mode(), in front of the machine's write.

**This is the only write in the project without the power-cycle backstop.**
Everywhere else, settings live in volatile EC RAM and a full power cycle
restores factory defaults. EFI variables are non-volatile, so set_mode()
requires an explicit confirm= rather than being reachable by an accidental
call, and the BIOS menu is the way back (which is why a mode the BIOS menu
can't set is never written).
"""

from __future__ import annotations

import glob
import os

from vendors.models import GpuModes
from vendors.protocols import MachineError, MachineProtocol, Unsupported

from . import machine

PCI = "/sys/bus/pci/devices"
DRM = "/sys/class/drm"
# Every GPU mode a machine may have (config/schema/chassis/uniwill.yaml); each
# machine's class says which of them it has and which it writes.
MODE_IDS = ("dynamic", "dgpu", "igpu")
VENDOR_IDS = {"intel": "0x8086", "amd": "0x1002", "nvidia": "0x10de"}


class GpuModeError(RuntimeError):
    """Raised instead of writing something we cannot vouch for."""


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


def preflight(mode: str, igpu_vendor: str | None = None) -> list[dict]:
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
    igpu, _dgpu = topology(igpu_vendor)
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


def topology(igpu_vendor: str | None = None) -> tuple[bool, bool]:
    """(iGPU present, dGPU present) as the kernel sees it right now, by the
    vendors of the display controllers on the bus: an address can move when
    the mux removes a device (the G2's Radeon is at 07:00.0 in Hybrid).

    The dGPU is the NVIDIA one; the iGPU is `igpu_vendor`'s, or any other
    display controller when the machine doesn't name one.
    """
    vendors = _gpus_by_vendor()
    nvidia = VENDOR_IDS["nvidia"]
    if igpu_vendor is not None:
        igpu = VENDOR_IDS[igpu_vendor] in vendors
    else:
        igpu = bool(vendors - {nvidia})
    return igpu, nvidia in vendors


# -- the reading and the write --------------------------------------------------

def _machine(m: MachineProtocol | None) -> MachineProtocol | None:
    m = m if m is not None else machine.get()
    return m if m is not None and m.supports("gpu_mode") else None


def _risks(mode: str, igpu_vendor: str | None) -> list[dict]:
    try:
        return preflight(mode, igpu_vendor)
    except Exception:                                # noqa: BLE001
        return []                                    # never break the reading


def status(m: MachineProtocol | None = None) -> dict:
    """Never raises. The UI needs a reading even when the answer is 'unknown'."""
    m = _machine(m)
    if m is None:
        return {"supported": False}
    try:
        gm: GpuModes = m.gpu_modes()
    except (MachineError, Unsupported) as e:
        return {"supported": False, "error": str(e)}
    by_id = {x.id: x for x in gm.modes}
    igpu, dgpu = topology(gm.igpu_vendor)
    out = {"supported": True, "writable": any(x.writable for x in gm.modes),
           "igpu_present": igpu, "dgpu_present": dgpu,
           "recovery": gm.recovery,
           "modes": [{"id": x.id, "label": x.label, "note": x.note,
                      "risks": _risks(x.id, gm.igpu_vendor)}
                     for x in gm.modes if x.writable]}
    try:
        mode = m.current_gpu_mode()
    except (MachineError, Unsupported, OSError) as e:
        return {**out, "mode": None, "error": str(e)}
    if mode is None:
        return {**out, "mode": None,
                "error": "the stored value is not one this build knows; "
                         "refusing to interpret it"}

    cur = by_id[mode]
    out["mode"] = mode
    if not cur.writable:
        # Set from elsewhere (iGPU-only from Windows on a G2): show it as
        # current, offer it as no target -- picking the current mode is a no-op.
        out["modes"].append({"id": mode, "label": cur.label, "note": cur.note,
                             "risks": []})
    out["label"] = cur.label
    out["note"] = cur.note
    # The stored mode versus the GPU driving the panel. They differ exactly
    # when a change has been written but not yet applied, which is a normal
    # state worth naming rather than a fault. None where it can't be told.
    if cur.panel is not None:
        owner = panel_vendor()
        out["panel_gpu"] = owner
        out["reboot_pending"] = None if owner is None else owner != cur.panel
    else:
        out["reboot_pending"] = None
    return out


def set_mode(mode: str, confirm: bool = False, acknowledge_risks: bool = False,
             m: MachineProtocol | None = None) -> dict:
    """Store `mode` for the next boot. Takes effect then, not now.

    Two gates, for two different mistakes. `confirm` stops an accidental call
    reaching non-volatile firmware at all. `acknowledge_risks` stops a
    *deliberate* call going through when preflight() has found something that
    will plausibly leave this machine without a desktop -- because that failure
    appears one reboot later, with no way back except the BIOS.

    The machine's own refusals (variables it can't read as measured, a byte
    it doesn't know, a mode the BIOS couldn't undo) come first: "these
    variables disagree" is a more fundamental refusal than "this might not
    boot", and must be reported as itself.
    """
    if not confirm:
        raise GpuModeError("set_mode requires confirm=True: this writes "
                           "non-volatile firmware state and a power cycle will "
                           "not undo it")
    m = _machine(m)
    if m is None:
        raise GpuModeError("this machine has no GPU mode this build can switch")
    try:
        gm = m.gpu_modes()
        spec = next((x for x in gm.modes if x.id == mode), None)
        if spec is None:
            raise GpuModeError(f"unknown mode {mode!r}")
        if not spec.writable:
            raise GpuModeError(
                f"{spec.label} is not offered on the {m.name}: the BIOS menu "
                "cannot set it, so the BIOS could not undo it. Nothing was written")
        was = m.current_gpu_mode()
        if was is None:
            raise GpuModeError("the stored value is not a known mode; refusing "
                               "to overwrite what this build cannot interpret")
        if was == mode:
            return {"ok": True, "changed": False, "mode": mode,
                    "message": f"already {spec.label}"}

        risks = preflight(mode, gm.igpu_vendor)
        if risks and not acknowledge_risks:
            raise GpuModeError(
                f"refusing to write {spec.label} without acknowledge_risks=True. "
                + " ".join(f"{r['name']}: {r['detail']}." for r in risks)
                + " " + gm.recovery)

        changed = m.set_gpu_mode(mode)
    except (MachineError, Unsupported) as e:
        raise GpuModeError(str(e)) from e
    return {"ok": True, "changed": changed, "mode": mode, "was": was,
            "message": (f"{spec.label} will take effect after a reboot" if changed
                        else f"already {spec.label}"),
            "recovery": gm.recovery}
