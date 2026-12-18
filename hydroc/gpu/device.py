# SPDX-License-Identifier: MIT
"""
hydroc.gpu.device — the discrete GPU as the kernel sees it: where it is, who
holds it open, and whether runtime PM has it asleep.

Reading any of this never wakes the GPU, unlike a driver client such as
nvidia-smi.
"""

from __future__ import annotations

import glob
import os
import time


def _read(path: str) -> str | None:
    try:
        with open(path) as fh:
            return fh.read().strip()
    except OSError:
        return None


def find_dgpu(pci: str = "/sys/bus/pci/devices") -> str | None:
    """The NVIDIA display controller's sysfs directory. Resolved, never
    hardcoded: bus numbers move with firmware and slot changes."""
    for dev in sorted(glob.glob(os.path.join(pci, "*"))):
        if _read(os.path.join(dev, "vendor")) == "0x10de" \
                and (_read(os.path.join(dev, "class")) or "").startswith("0x03"):
            return dev
    return None


def dgpu_nodes(dgpu: str | None) -> set[str]:
    """Device nodes that reach the RTX: the NVIDIA character devices, and the
    DRM card and render nodes the kernel attached to that PCI device."""
    nodes = set(glob.glob("/dev/nvidia*"))
    if dgpu:
        nodes |= {"/dev/dri/" + os.path.basename(p)
                  for p in glob.glob(os.path.join(dgpu, "drm", "*"))
                  if os.path.basename(p).startswith(("card", "renderD"))}
    return nodes


def dgpu_holders(dgpu: str | None) -> list[str]:
    """Processes with an RTX node open.

    Holding is not using: Xwayland and Firefox's decoder hold it while it
    sleeps. Only meaningful next to an awake state, and a /proc walk, so it is
    asked for on demand -- never from the watcher's two-second loop.
    """
    nodes, out = dgpu_nodes(dgpu), set()
    for fd_dir in glob.glob("/proc/[0-9]*/fd"):
        pid = fd_dir.split("/")[2]
        try:
            links = {os.readlink(os.path.join(fd_dir, f))
                     for f in os.listdir(fd_dir)}
        except OSError:
            continue
        if links & nodes:
            out.add(f"{_read(f'/proc/{pid}/comm') or '?'} ({pid})")
    return sorted(out)


def dgpu_displays(dgpu: str | None) -> list[str]:
    """Connectors wired to the RTX with a display on them ("HDMI-A-1").
    While one is lit, the RTX scans it out and cannot sleep."""
    if not dgpu:
        return []
    return sorted(os.path.basename(c).split("-", 1)[1]
                  for c in glob.glob(os.path.join(dgpu, "drm", "card*", "card*-*"))
                  if _read(os.path.join(c, "status")) == "connected")


def runtime_d3(dgpu: str | None, nvidia: str = "/proc/driver/nvidia/gpus") -> bool | None:
    """Whether the NVIDIA driver lets the RTX power off when idle, from its
    "Runtime D3 status" line: "Enabled (fine-grained)", or "Disabled by
    default" when the driver chose not to (NVreg_DynamicPowerManagement).
    None when the driver doesn't say."""
    if not dgpu:
        return None
    text = _read(os.path.join(nvidia, os.path.basename(dgpu), "power")) or ""
    for line in text.splitlines():
        key, _, value = line.partition(":")
        if key.strip() == "Runtime D3 status":
            return value.strip().startswith("Enabled")
    return None


def never_suspended(dgpu: str | None) -> bool:
    """True when runtime PM has not had the RTX asleep once since boot."""
    return bool(dgpu) and _read(os.path.join(dgpu, "power", "runtime_suspended_time")) == "0"


def _uptime() -> float:
    with open("/proc/uptime") as fh:
        return float(fh.read().split()[0])


def rtx_state(dgpu: str | None) -> str | None:
    """'suspended' | 'active' | ... from runtime PM. Reading it never wakes
    the GPU -- unlike nvidia-smi, which is a client and would."""
    return _read(os.path.join(dgpu, "power", "runtime_status")) if dgpu else None


class RtxWatch:
    """How long the discrete GPU has been awake, as far as anyone has
    looked: read when asked, since runtime PM announces nothing. When it
    hasn't slept once since boot, that is since boot."""

    def __init__(self, dgpu: str | None) -> None:
        self._dgpu = dgpu
        self.awake_since: float | None = None

    def status(self) -> dict:
        """Present or not, its runtime PM state, how long it's been awake,
        and, while it is, why: whether the driver lets it sleep at all, the
        displays lit on it, and the processes holding it open."""
        state = rtx_state(self._dgpu)
        if state != "active":
            self.awake_since = None
            return {"present": self._dgpu is not None, "state": state}
        self.awake_since = self.awake_since or self._woke()
        return {"present": True, "state": state,
                "awake_s": round(time.time() - self.awake_since),
                "runtime_d3": runtime_d3(self._dgpu),
                "displays": dgpu_displays(self._dgpu),
                "holders": dgpu_holders(self._dgpu)}    # a /proc walk: only then

    def _woke(self) -> float:
        """When it woke: at boot if it never slept, else now -- the first
        look, as runtime PM keeps no wake time."""
        now = time.time()
        return now - _uptime() if never_suspended(self._dgpu) else now
