# SPDX-License-Identifier: MIT
"""The running machine's CPU and GPUs, as the kernel reports them, and
whether a variant in config/ can be this machine by them.

One model can ship with an Intel or an AMD CPU, and DMI may name both the
same: config/ tells them apart by the makers and models of the CPU and
discrete GPU (cpu_vendor, cpu_models, gpu_vendor, gpu_models), and this
reads what to compare them with. The sources are on every Linux: /proc/cpuinfo, the PCI devices
in sysfs, and the PCI ID list (pciutils' and hwdata's pci.ids) for a GPU's
name.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping

from vendors.models import Gpu, Silicon

# /proc/cpuinfo's vendor_id -> the maker as config/ names it.
CPU_VENDORS = {"GenuineIntel": "intel", "AuthenticAMD": "amd"}
# PCI vendor IDs -> the maker as config/ names it.
PCI_VENDORS = {0x8086: "intel", 0x1002: "amd", 0x1022: "amd", 0x10DE: "nvidia"}
DISPLAY_CLASS = 0x03                    # PCI base class: display controller
# Where distributions put the PCI ID list (Fedora and Arch, Debian, others).
PCI_IDS = ("usr/share/hwdata/pci.ids", "usr/share/misc/pci.ids", "usr/share/pci.ids")
_WORD = re.compile(r"[a-z0-9]+")


def read(root: str = "/") -> Silicon:
    """The CPU and every display controller; what can't be read is left out."""
    vendor, name = _cpu(root)
    return Silicon(cpu_vendor=vendor, cpu_name=name, gpus=_gpus(root))


def fits(found: Silicon, variant: Mapping) -> bool:
    """Whether a variant with these identity fields can be the machine found.

    The CPU must be the maker read and one of the models, where read. The discrete GPU
    is a display controller another maker than the CPU's made; with none of
    those seen (one hidden by the graphics mode, say, or an AMD GPU beside
    an AMD CPU) the GPU isn't checked, and a GPU without a name is checked
    by its maker alone."""
    if found.cpu_vendor is not None and variant["cpu_vendor"] != found.cpu_vendor:
        return False
    if found.cpu_name and not _named_any(variant["cpu_models"], found.cpu_name):
        return False
    discrete = [g for g in found.gpus if g.vendor != found.cpu_vendor]
    return not discrete or any(
        g.vendor == variant["gpu_vendor"]
        and (not g.name or _named_any(variant["gpu_models"], g.name))
        for g in discrete)


def _named_any(models: list[str], name: str) -> bool:
    """For one of `models`, each of its words ("ryzen_9955hx3d") is a word
    of `name`."""
    words = set(_WORD.findall(name.lower()))
    return any(set(model.split("_")) <= words for model in models)


def _cpu(root: str) -> tuple[str | None, str]:
    vendor, name = None, ""
    try:
        with open(os.path.join(root, "proc/cpuinfo"), encoding="utf-8",
                  errors="replace") as fh:
            for line in fh:
                key, _, value = line.partition(":")
                key, value = key.strip(), value.strip()
                if key == "vendor_id" and vendor is None:
                    vendor = CPU_VENDORS.get(value)
                elif key == "model name" and not name:
                    name = value
                if vendor and name:
                    break
    except OSError:
        pass
    return vendor, name


def _gpus(root: str) -> tuple[Gpu, ...]:
    devices = os.path.join(root, "sys/bus/pci/devices")
    try:
        names = sorted(os.listdir(devices))
    except OSError:
        return ()
    found = []
    for dev in names:
        cls, vendor = _hex(devices, dev, "class"), _hex(devices, dev, "vendor")
        if cls is None or cls >> 16 != DISPLAY_CLASS or vendor not in PCI_VENDORS:
            continue
        device = _hex(devices, dev, "device")
        found.append(Gpu(PCI_VENDORS[vendor],
                         _pci_name(root, vendor, device) if device is not None else ""))
    return tuple(found)


def _hex(devices: str, dev: str, attr: str) -> int | None:
    try:
        with open(os.path.join(devices, dev, attr), encoding="ascii") as fh:
            return int(fh.read().strip(), 16)
    except (OSError, ValueError):
        return None


def _pci_name(root: str, vendor: int, device: int) -> str:
    """The device's name in the first PCI ID list found; "" without one.

    The list has a vendor line ("10de  NVIDIA Corporation"), then its
    devices indented one tab ("\\t2c18  GB203M / GN22 [GeForce RTX ...]")."""
    want_vendor, want_device = f"{vendor:04x}", f"\t{device:04x}"
    for rel in PCI_IDS:
        try:
            with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as fh:
                inside = False
                for line in fh:
                    if line.startswith("#") or not line.strip():
                        continue
                    if not line.startswith("\t"):
                        if inside:
                            return ""
                        inside = line.startswith(want_vendor + " ")
                    elif inside and line.startswith(want_device + " "):
                        return line[len(want_device):].strip()
        except OSError:
            continue
        return ""
    return ""
