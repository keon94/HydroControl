# SPDX-License-Identifier: MIT
"""Fedora, and distributions built on it (RHEL-likes, Nobara, ...).

Tested on Fedora 45 (HYDROC-16 G2). Package names checked against Fedora's
repositories. Fedora does not package acpi_call, so it comes from source
through DKMS -- the generic hint.
"""

from vendors.compat import override

from .platform import Platform


class Fedora(Platform):
    key = "fedora"
    name = "Fedora"
    ids = ("fedora", "rhel", "centos")
    tested = True

    PACKAGES = {
        "gcc": "gcc", "make": "make", "dkms": "dkms", "patch": "patch",
        "python": "python3", "pipx": "pipx",
        "gtk4": "gtk4", "webkit": "webkitgtk6.0", "gobject": "python3-gobject",
        "pyyaml": "python3-pyyaml", "jsonschema": "python3-jsonschema",
        "natsort": "python3-natsort",
        "fastapi": "python3-fastapi", "uvicorn": "python3-uvicorn",
        "typer": "python3-typer",
    }

    @override
    def package(self, need, kernel):
        if need == "headers":
            return f"kernel-devel-{kernel}"
        return self.PACKAGES[need]

    @override
    def install_command(self, packages):
        return "sudo dnf install " + " ".join(packages)


PLATFORM = Fedora
