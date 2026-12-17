# SPDX-License-Identifier: MIT
"""Arch, and distributions built on it (CachyOS, EndeavourOS, Manjaro, ...).

Tested on CachyOS (HYDROC-16 G1). The headers package follows the kernel
actually running -- linux-cachyos needs linux-cachyos-headers, not
linux-headers -- so it is asked of pacman rather than assumed.
"""

import subprocess

from vendors.compat import override

from .platform import Platform


class Arch(Platform):
    key = "arch"
    name = "Arch Linux"
    ids = ("arch", "archlinux", "cachyos", "endeavouros", "manjaro")
    tested = True

    PACKAGES = {
        "gcc": "base-devel", "make": "base-devel", "dkms": "dkms",
        "patch": "base-devel",
        "python": "python", "pipx": "python-pipx",
        "gtk4": "gtk4", "webkit": "webkitgtk-6.0", "gobject": "python-gobject",
        "pyyaml": "python-yaml", "jsonschema": "python-jsonschema",
        "natsort": "python-natsort",
        "fastapi": "python-fastapi", "uvicorn": "python-uvicorn",
        "typer": "python-typer",
    }

    @override
    def package(self, need, kernel):
        if need == "headers":
            return f"{self.kernel_package(kernel)}-headers"
        return self.PACKAGES[need]

    @staticmethod
    def kernel_package(kernel: str) -> str:
        """The package that owns the running kernel: linux, linux-lts,
        linux-cachyos, ... Falls back to linux."""
        try:
            r = subprocess.run(["pacman", "-Qqo", f"/usr/lib/modules/{kernel}/vmlinuz"],
                               capture_output=True, text=True, timeout=30)
            name = r.stdout.strip().splitlines()[0] if r.returncode == 0 else ""
        except (OSError, subprocess.SubprocessError, IndexError):
            name = ""
        return name or "linux"

    @override
    def install_command(self, packages):
        # paru, not pacman: acpi_call-dkms has lived in the AUR.
        return "paru -S " + " ".join(packages)

    @override
    def acpi_call_hint(self):
        return "acpi_call-dkms:  paru -S acpi_call-dkms"


PLATFORM = Arch
