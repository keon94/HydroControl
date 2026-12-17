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


def rtx_state(dgpu: str | None) -> str | None:
    """'suspended' | 'active' | ... from runtime PM. Reading it never wakes
    the GPU -- unlike nvidia-smi, which is a client and would."""
    return _read(os.path.join(dgpu, "power", "runtime_status")) if dgpu else None


class RtxWatch:
    """How long the discrete GPU has been awake, as far as anyone has
    looked: read when asked, since runtime PM announces nothing."""

    def __init__(self, dgpu: str | None) -> None:
        self._dgpu = dgpu
        self.awake_since: float | None = None

    def status(self) -> dict:
        """Present or not, its runtime PM state, how long it's been awake,
        and, while it is, the processes holding it open."""
        import time
        state = rtx_state(self._dgpu)
        if state == "active":
            self.awake_since = self.awake_since or time.time()
        else:
            self.awake_since = None
        out = {"present": self._dgpu is not None, "state": state,
               "awake_s": (round(time.time() - self.awake_since)
                           if self.awake_since else None)}
        if state == "active":
            out["holders"] = dgpu_holders(self._dgpu)    # a /proc walk: only then
        return out
