# SPDX-License-Identifier: MIT
"""What pkexec may run as root, and running it without blocking the window.

pkexec used to run the installer and the daemon straight from the checkout.
Anything able to edit the checkout could change what ran, and the user then
approved it in a genuine password dialog. So only a tree whose Makefile and
packages are all root's alone is offered to pkexec: this checkout if it is
one, else the copy `make install` deploys (INSTALL_ROOT).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections.abc import Callable

from gi.repository import Gio, GLib

from desktop.window.models import Command, Outcome
from desktop.window.service import SERVICE
from hydroc.security import trust
from install.deploy import INSTALL_ROOT

# Everything root runs from the tree: the installer, the engine, the vendor
# code and config, the driver patches built into the kernel module, and the
# interfaces the daemon serves or the installer copies into the system.
TRUSTED_DIRS = ("hydroc", "install", "vendors", "config", "patches", "api", "desktop", "web")
CHECKOUT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TAIL_LINES = 6


def privileged_root(here: str | None = None) -> tuple[str | None, str]:
    """The tree pkexec may run as root, or None and why not."""
    here = here or CHECKOUT
    for root in dict.fromkeys([here, INSTALL_ROOT]):
        if (trust.root_only(os.path.join(root, "Makefile"))
                and all(trust.tree_root_only(os.path.join(root, d)) for d in TRUSTED_DIRS)):
            return root, ""
    return None, (f"Refusing to ask for root: {here} can be changed without root, "
                  f"and no root-owned copy was found at {INSTALL_ROOT}. Run "
                  f"'make install' in your checkout to deploy one.")


def repair_command() -> Command:
    """`make repair` (install/repair.py) in the trusted tree, through pkexec."""
    if not shutil.which("pkexec"):
        return Command(refused="pkexec is not installed, so this cannot ask for permission")
    make = shutil.which("make")
    if not make:
        return Command(refused="make is not installed, so the module cannot be rebuilt")
    root, why = privileged_root()
    if root is None:
        return Command(refused=why)
    return Command(argv=("pkexec", make, "-C", root, "repair"))


def start_command(installed: bool) -> Command:
    """Start the daemon through pkexec.

    Through systemd when its unit is installed: journal logging, a clean
    shutdown and one owner of the process. A detached root Python is worse in
    each of those, so it is only the fallback when there is no unit.
    """
    if not shutil.which("pkexec"):
        return Command(refused="pkexec not found -- start the daemon manually")
    if installed:
        return Command(argv=("pkexec", "systemctl", "start", SERVICE))
    root, why = privileged_root()
    if root is None:
        return Command(refused=why)
    return Command(argv=("pkexec", "env", f"PYTHONPATH={root}", sys.executable,
                         "-m", "hydroc.server"), detached=True)


def run(command: Command, on_done: Callable[[Outcome], None]) -> None:
    """Run a command, telling on_done how it went on the main loop. The
    password prompt and a rebuild can take minutes; the window stays live."""
    if command.refused:
        on_done(Outcome(ok=False, error=command.refused))
        return
    if command.detached:
        _detach(command, on_done)
        return
    try:
        proc = Gio.Subprocess.new(list(command.argv), Gio.SubprocessFlags.STDOUT_PIPE
                                  | Gio.SubprocessFlags.STDERR_MERGE)
    except GLib.Error as e:
        on_done(Outcome(ok=False, error=e.message))
        return
    proc.communicate_utf8_async(None, None, _finished, on_done)


def _finished(proc: Gio.Subprocess, result: Gio.AsyncResult,
              on_done: Callable[[Outcome], None]) -> None:
    try:
        _ok, out, _err = proc.communicate_utf8_finish(result)
    except GLib.Error as e:
        on_done(Outcome(ok=False, error=e.message))
        return
    if proc.get_successful():
        on_done(Outcome(ok=True))
        return
    tail = "\n".join((out or "").splitlines()[-TAIL_LINES:]).strip()
    on_done(Outcome(ok=False, error=tail or "it did not succeed"))


def _detach(command: Command, on_done: Callable[[Outcome], None]) -> None:
    """Leave it running in a session of its own, past this window."""
    try:
        subprocess.Popen(list(command.argv), start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e:
        on_done(Outcome(ok=False, error=str(e)))
        return
    on_done(Outcome(ok=True))
