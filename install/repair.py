# SPDX-License-Identifier: MIT
"""make repair -- fix what doctor finds broken, and nothing else.

One implementation, three callers: `make repair` in a terminal, the daemon's
/api/repair (the app's Repair button while the daemon runs), and the desktop
window through pkexec when it does not. Each check doctor fails names the
repair that fixes it (hydroc/support/health.py, REPAIR_*):

    module    rebuild and reinstall uniwill-laptop (the stock source for the
              running kernel, plus this machine's file in patches/). The
              usual cause of everything going quiet after a kernel update:
              one installed offline, so DKMS couldn't fetch the source
    modprobe  acpi_call is installed, just not loaded
    reload    the driver is bound but the EC is not listening (0x0741 bit 0
              clear); unloading and loading it re-arms host control

It only acts on a check that has failed (or, for the module, one that passes
degraded: bound but not DKMS-managed), so it cannot reinstall a healthy
system by accident.
"""

from __future__ import annotations

import os
import subprocess

from . import install
from .platform import Abort, Platform, bad, ok, step, warn

from hydroc.core.profile_store import open_profile_store  # noqa: E402
from hydroc.support.health import (REPAIR_MODPROBE, REPAIR_MODULE, REPAIR_RELOAD,  # noqa: E402
                                   diagnose)
from hydroc.core.hardware import Hardware  # noqa: E402

ORDER = (REPAIR_MODULE, REPAIR_MODPROBE, REPAIR_RELOAD)


def plan(checks: list[dict]) -> list[str]:
    """The repairs these checks call for, in the order they are done.

    A rebuild reloads the driver itself, so it makes a separate reload
    redundant."""
    kinds = {c.get("repair") for c in checks if not c["ok"]}
    if any(c["ok"] and c.get("repair") == REPAIR_MODULE for c in checks):
        kinds.add(REPAIR_MODULE)         # bound, but not DKMS-managed
    if REPAIR_MODULE in kinds:
        kinds.discard(REPAIR_RELOAD)
    return [k for k in ORDER if k in kinds]


def check_build_tools(plat: Platform) -> None:
    """What a rebuild needs -- narrower than an install, which also wants
    the RGB library and the desktop app's dependencies."""
    kernel = os.uname().release
    needs = []
    if not os.path.isdir(f"/lib/modules/{kernel}/build"):
        needs.append("headers")
    needs += [t for t in ("gcc", "make", "dkms", "patch") if not install.have(t)]
    if needs:
        for n in needs:
            bad(plat.package(n, kernel))
        print("\nInstall these first:")
        for line in plat.missing_hint(needs, kernel):
            print(f"  {line}")
        raise Abort("cannot rebuild the module without them")


def reload_driver() -> None:
    # Never unload without a file to load back: after a kernel upgrade the
    # unload succeeds and the reload cannot, leaving no driver and 0x0741
    # bit 0 clear until a reboot. Check before touching anything.
    safe, why = install.kmod.safe_to_reload(install.DKMS_NAME)
    if not safe:
        raise Abort(f"refusing to reload the driver: {why}\n       Reboot, then try again.")
    for cmd in (["modprobe", "-r", install.DKMS_NAME], ["modprobe", install.DKMS_NAME]):
        r = install.run(cmd, timeout=60)
        if r.returncode != 0:
            print((r.stdout + r.stderr).strip())
            raise Abort(f"{' '.join(cmd)} failed")
    ok("driver reloaded; host control re-armed")
    # Re-arming host control leaves the EC at its defaults, so put the saved
    # profile back rather than leaving the user at the firmware's.
    profile, _ = open_profile_store().load()
    changes = Hardware().apply(profile)
    failed = [c for c in changes if not c.ok]
    if failed:
        warn(f"saved profile re-applied with {len(failed)} failure(s)")
    else:
        ok("saved profile re-applied")


def main(plat: Platform) -> int:
    step("Diagnosing")
    actions = plan(diagnose(Hardware()))
    if not actions:
        ok("nothing to repair")
        return 0
    install.require_root()
    for a in actions:
        if a == REPAIR_MODULE:
            check_build_tools(plat)
            install.install_module(rebuild=True)
        elif a == REPAIR_MODPROBE:
            step("Loading acpi_call")
            r = install.run(["modprobe", "acpi_call"], timeout=60)
            if r.returncode != 0:
                print((r.stdout + r.stderr).strip())
                raise Abort("modprobe acpi_call failed")
            ok("acpi_call loaded")
        elif a == REPAIR_RELOAD:
            step("Reloading uniwill-laptop")
            reload_driver()
    step("Verifying")
    return install.doctor()


def run_as_subprocess(root: str, timeout: int = 900) -> subprocess.CompletedProcess:
    """`make repair`'s logic from a process that is already root (the daemon),
    in a fresh interpreter so a rebuild's output and failures stay its own."""
    import sys
    return subprocess.run([sys.executable, "-E", "-s", "-m", "install", "repair"],
                          cwd=root, capture_output=True, text=True, timeout=timeout)
