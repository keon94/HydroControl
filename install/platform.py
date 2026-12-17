# SPDX-License-Identifier: MIT
"""What differs between Linux distributions, and nothing else.

install.py does everything that is the same everywhere: identify the
machine, build the module with DKMS, install the systemd units. A Platform
answers the questions whose answers depend on the distribution -- mostly
what a missing thing is called in its package manager, and how to install
acpi_call, which some distributions package and others do not.

One subclass per distribution, one module each (arch.py, fedora.py,
opensuse.py), chosen at run time from /etc/os-release by install.detect().
Anything not recognised gets Platform itself: generic names, no package
manager command, the same install otherwise.

A subclass that needs a shell step can ship <name>.sh beside its module and
call self.run_sh("<name>").

This module is imported by root, by name, from inside the package -- never
run as a script, which would put this directory first on sys.path and let
this file shadow the standard library's `platform`.
"""

from __future__ import annotations

import os
import subprocess
import sys

PKG_DIR = os.path.dirname(os.path.abspath(__file__))

# What install.py may find missing. Keys, not package names: each Platform
# maps them to its own names.
NEEDS = ("headers", "gcc", "make", "dkms", "patch", "python", "pipx",
         "gtk4", "webkit", "gobject", "fastapi", "uvicorn", "typer")

ACPI_CALL_GIT = "https://github.com/nix-community/acpi_call.git"


# ── output ───────────────────────────────────────────────────────────────────
# Shared by install.py, repair.py and the platforms, so every line looks the
# same whoever prints it.

class Abort(SystemExit):
    """Stop the install with a reason. Exit status 1."""

    def __init__(self, why: str):
        super().__init__(1)
        self.why = why


_TTY = sys.stdout.isatty()


def _c(code: str, s: str) -> str:
    return f"\033[{code}m{s}\033[0m" if _TTY else s


def red(s: str) -> str:
    return _c("31", s)


def ok(msg: str) -> None:
    print(f"  {_c('32', '✓')} {msg}")


def bad(msg: str) -> None:
    print(f"  {_c('31', '✗')} {msg}")


def warn(msg: str) -> None:
    print(f"  {_c('33', '!')} {msg}")


def step(title: str) -> None:
    print(f"\n{_c('1', title)}")


# ── os-release ───────────────────────────────────────────────────────────────

def os_release(paths=("/etc/os-release", "/usr/lib/os-release")) -> dict:
    """os-release as a dict, unquoted. Empty if neither file exists."""
    for p in paths:
        try:
            with open(p, encoding="utf-8") as fh:
                text = fh.read()
        except OSError:
            continue
        out = {}
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            out[k] = v.strip().strip("'\"")
        return out
    return {}


# ── the interface ────────────────────────────────────────────────────────────

class Platform:
    """The generic answer. Subclasses override what their distribution names
    differently; anything they leave alone stays generic."""

    key = "generic"
    name = "this distribution"
    # os-release ID / ID_LIKE values this platform claims.
    ids: tuple[str, ...] = ()
    # Whether an install has been seen through on this distribution. An
    # untested platform says so, so a wrong package name reads as a guess.
    tested = False

    def __init__(self, osr: dict | None = None):
        self.osr = osr or {}

    # Which distribution -- install.detect() asks every platform.
    @classmethod
    def claims(cls, osr: dict) -> int:
        """0 no, 1 by ID_LIKE, 2 by ID. The highest claim wins."""
        if osr.get("ID", "").lower() in cls.ids:
            return 2
        like = osr.get("ID_LIKE", "").lower().split()
        return 1 if any(i in cls.ids for i in like) else 0

    @property
    def pretty(self) -> str:
        return self.osr.get("PRETTY_NAME") or self.osr.get("NAME") or self.name

    # Package names.
    def package(self, need: str, kernel: str) -> str:
        """The package that provides `need` (one of NEEDS)."""
        return {
            "headers": f"kernel headers for {kernel}",
            "gcc": "gcc", "make": "make", "dkms": "dkms", "patch": "patch",
            "python": "python3", "pipx": "pipx", "gtk4": "GTK 4",
            "webkit": "WebKitGTK 6.0", "gobject": "PyGObject",
            "pyyaml": "PyYAML", "jsonschema": "jsonschema (4.18 or later)",
            "natsort": "natsort", "fastapi": "FastAPI", "uvicorn": "uvicorn",
            "typer": "Typer",
        }[need]

    def install_command(self, packages: list[str]) -> str | None:
        """The command that installs `packages`, or None if there is none."""
        return None

    def missing_hint(self, needs: list[str], kernel: str) -> list[str]:
        """Lines telling the user how to install what is missing."""
        pkgs = list(dict.fromkeys(self.package(n, kernel) for n in needs))
        cmd = self.install_command(pkgs)
        lines = [cmd] if cmd else [f"install: {', '.join(pkgs)}"]
        if not self.tested:
            lines.append(f"(package names for {self.pretty} are untested -- "
                         "correct them in install/ if they are wrong)")
        return lines

    # acpi_call: how HydroControl reaches the EC. Not every distribution
    # packages it; its upstream ships DKMS targets, which is the generic way.
    def acpi_call_hint(self) -> str:
        return ("acpi_call (register it with DKMS from source):\n"
                f"      git clone {ACPI_CALL_GIT}\n"
                "      make -C acpi_call dkms.conf\n"
                "      sudo make -C acpi_call dkms-add dkms-build dkms-install")

    # Shell steps a platform cannot express as well in Python.
    def run_sh(self, name: str, *args: str, check: bool = True
               ) -> subprocess.CompletedProcess:
        """Run <name>.sh from this package with bash."""
        path = os.path.join(PKG_DIR, f"{name}.sh")
        if not os.path.isfile(path):
            raise FileNotFoundError(path)
        return subprocess.run(["bash", path, *args], check=check)
