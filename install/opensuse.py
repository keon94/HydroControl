# SPDX-License-Identifier: MIT
"""openSUSE Tumbleweed and Leap.

UNTESTED: no install has been seen through on openSUSE, and these names were
not checked against its repositories. The installer says so when it prints
them. GTK and WebKit are named by their GObject typelibs, which is what the
desktop app actually imports. acpi_call comes from source through DKMS (the
generic hint).
"""

from vendors.compat import override

from .platform import Platform


class OpenSUSE(Platform):
    key = "opensuse"
    name = "openSUSE"
    ids = ("opensuse", "opensuse-tumbleweed", "opensuse-leap",
           "opensuse-slowroll", "suse", "sles")
    tested = False

    PACKAGES = {
        "gcc": "gcc", "make": "make", "dkms": "dkms", "patch": "patch",
        "python": "python3", "pipx": "python3-pipx",
        "gtk4": "typelib-1_0-Gtk-4_0", "webkit": "typelib-1_0-WebKit-6_0",
        "gobject": "python3-gobject",
        "pyyaml": "python3-PyYAML", "jsonschema": "python3-jsonschema",
        "natsort": "python3-natsort",
        "fastapi": "python3-fastapi", "uvicorn": "python3-uvicorn",
        "typer": "python3-typer",
    }

    @override
    def package(self, need, kernel):
        if need == "headers":
            # "6.12.3-1-default" -> kernel-default-devel
            flavour = kernel.rsplit("-", 1)[-1] if "-" in kernel else "default"
            return f"kernel-{flavour}-devel"
        return self.PACKAGES[need]

    @override
    def install_command(self, packages):
        return "sudo zypper install " + " ".join(packages)


PLATFORM = OpenSUSE
