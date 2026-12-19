# SPDX-License-Identifier: MIT
"""
engine.support.health — what's wrong with this install, and how to fix it.

One diagnosis, three presentations: `engine.cli doctor`, the daemon's
/api/health and the desktop app's own check, so none can disagree with
another about what is wrong or how to fix it.

A system update breaking things does not announce itself: the symptom is
"hwmon is down", not "your kernel changed". Users should not have to know
that re-running the installer is the fix, so each check carries its own
remedy and, where we can actually perform it, a `repair` action.
"""

from __future__ import annotations

import glob
import json
import os
import subprocess
import urllib.request

from engine.core import machine

# What a failed check's `repair` names: an action the app can perform.
# Anything else the user has to do themselves.
REPAIR_MODULE = "module"      # rebuild + reinstall the platform driver
REPAIR_MODPROBE = "modprobe"  # the module exists, it just is not loaded
REPAIR_RELOAD = "reload"      # the module is bound but the EC is not listening

SUPPORTED_REMEDY = (
    "OpenChassis runs on the machines in config/ only. EC register "
    "layouts differ between chassis; do not run it elsewhere. If you have just flashed firmware and DMI is "
    "blank, re-stamp it with the vendor's DMI tool, or set "
    "OPENCHASSIS_ASSUME_SUPPORTED=1 if you are certain this is the right "
    "machine.")
CONFIG_REMEDY = (
    "Install PyYAML and jsonschema 4.18 or later for the system Python "
    "(Fedora: python3-pyyaml python3-jsonschema; Arch: python-yaml "
    "python-jsonschema).")


def diagnose(hw) -> list[dict]:
    """Every check, in order, as {name, ok, detail, remedy, repair,
    optional, unknown, needs_root}."""
    return Diagnosis(hw).run()


def server_get(path: str, timeout: float = 3.0) -> dict | None:
    """GET one of the running server's routes; None if it isn't running."""
    from engine.server.consts_server import HOST, PORT
    try:
        with urllib.request.urlopen(f"http://{HOST}:{PORT}{path}", timeout=timeout) as r:
            return json.load(r)
    except (OSError, ValueError):
        return None


def _module_hint(name: str) -> str:
    """The installer's own advice for this distribution (install/), so doctor
    and `make check` say the same thing."""
    try:
        from install.install import detect
        return getattr(detect(), f"{name}_hint")()
    except Exception:                     # noqa: BLE001 -- a hint, never fatal
        return f"{name} (from your distribution, or from source with DKMS)"


def _quiet(cmd: list[str]) -> subprocess.CompletedProcess | None:
    """`cmd`'s result, or None if it couldn't run: a check, never fatal."""
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None


class Diagnosis:
    """One pass over the checks, each a method adding to the list."""

    def __init__(self, hw) -> None:
        self._hw = hw
        self._out: list[dict] = []
        self._root = os.geteuid() == 0
        self._running = os.uname().release
        self._driver = machine.driver()
        self._pending = False

    def run(self) -> list[dict]:
        self._machine()
        self._kernel_tree()
        self._driver_bound()
        self._driver_health()
        self._required_modules()
        self._running_as_root()
        self._readers()
        self._lighting()
        self._dock()
        return self._out

    def _add(self, name: str, ok, detail: str, remedy: str | None = None, *,
             repair: str | None = None, optional: bool = False,
             needs_root: bool = False) -> None:
        # A check that cannot run without root is UNKNOWN when we are not root,
        # not FAILED. Reporting "keyboard RGB unavailable" to an unprivileged
        # caller is simply false -- the daemon runs as root and it works there.
        unknown = bool(needs_root and not self._root and not ok)
        self._out.append({"name": name, "ok": bool(ok), "detail": detail,
                          "remedy": None if unknown else remedy,
                          "repair": None if unknown else repair,
                          "optional": optional, "unknown": unknown,
                          "needs_root": bool(needs_root)})

    def _machine(self) -> None:
        """Right machine? Asked of config/ by DMI alone (the doctor may not
        be root; the chassis reading needs acpi_call). The daemon confirms
        it before writing anything, so a pass here never means a write.

        OPENCHASSIS_ASSUME_SUPPORTED=1 covers DMI blank after a firmware flash; it
        stays visible when used, and chooses nothing."""
        verdict = machine.by_dmi()
        override = os.environ.get("OPENCHASSIS_ASSUME_SUPPORTED") == "1"
        unknown_machine = verdict.variant is None
        supported = verdict.supported or (override and unknown_machine)
        where = f"{verdict.vendor} / {verdict.shown}"
        if verdict.supported:
            detail = where if verdict.variant.untested is None else (
                f"{where} — untested on this model: {verdict.variant.untested}")
        elif verdict.variant is not None:
            detail = f"{where} — {verdict.why}"
        elif override:
            detail = (f"{where} — NOT identified ({verdict.why}); "
                      f"running on OPENCHASSIS_ASSUME_SUPPORTED=1")
        else:
            detail = f"this is {where}: {verdict.why}"
        if verdict.config_error is not None:
            detail = f"{verdict.why}: {verdict.config_error}"
        remedy = None if supported else (
            CONFIG_REMEDY if verdict.config_error is not None else SUPPORTED_REMEDY)
        self._add("supported model", supported, detail, remedy)

    def _kernel_tree(self) -> None:
        """Has a kernel upgrade removed the running kernel's modules? Nothing
        is broken while they stay resident, but nothing can be reloaded
        either, so no reload Repair is offered."""
        from engine.support.kmod import reboot_pending, running_kernel
        self._pending = reboot_pending()
        self._add("kernel module tree", not self._pending,
                  f"present for {running_kernel()}" if not self._pending
                  else f"MISSING for running kernel {running_kernel()}",
                  None if not self._pending else
                  "The kernel package was upgraded since this kernel booted, so its "
                  "modules are gone from disk. Nothing is broken yet -- the driver is "
                  "still resident -- but it cannot be reloaded, and reload repairs are "
                  "disabled, until you reboot.")

    def _vermagics(self, mod: str) -> set[str]:
        """The kernels `mod`'s built modules on disk were built for."""
        out = set()
        for ko in glob.glob(f"/lib/modules/{self._running}/**/{mod}.ko*", recursive=True):
            r = _quiet(["modinfo", ko])
            for line in (r.stdout if r else "").splitlines():
                if line.startswith("vermagic:"):
                    out.add(line.split()[1])
        return out

    def _driver_bound(self) -> None:
        """The chassis's kernel driver, built for the RUNNING kernel. A
        chassis without one skips this."""
        from engine.support import kmod
        mod = self._driver.module if self._driver is not None else None
        if mod is None:
            return
        label, bound = f"{mod} bound", self._hw.driver_bound()
        dkms = _quiet(["dkms", "status", "-m", mod])
        dkms_managed = bool(dkms) and self._running in dkms.stdout
        vermagics = self._vermagics(mod)
        if bound and dkms_managed:
            self._add(label, True, "driver attached, DKMS-managed")
        elif bound and self._pending:
            # DKMS reports per-kernel: while a reboot is pending it lists the
            # kernel booted next, not the one running. No rebuild is needed.
            self._add(label, True,
                      "driver attached; DKMS has built for a newer kernel than the running one",
                      "Not a fault. The kernel was upgraded since boot; reboot to load the "
                      "module DKMS has already built. No rebuild is needed.")
        elif bound and kmod.in_tree(mod):
            self._add(label, True, "driver attached, the kernel's own")
        elif bound:
            self._add(label, True, "driver attached, but NOT DKMS-managed",
                      "It will break on the next kernel update. Repair registers it with "
                      "DKMS so future updates rebuild it automatically.",
                      repair=REPAIR_MODULE)
        elif vermagics and self._running not in vermagics:
            self._add(label, False,
                      f"module was built for {sorted(vermagics)[0]}, running {self._running}",
                      "The kernel changed and the module was not rebuilt for it. This is "
                      "the usual cause of everything going quiet after a system update.",
                      repair=REPAIR_MODULE)
        else:
            self._add(label, False, "not loaded",
                      "The driver is not attached, so fans, temperatures, battery modes "
                      "and platform toggles are all unavailable. After a kernel update "
                      "installed offline, DKMS couldn't fetch the driver's source: "
                      "Repair builds it now.",
                      repair=REPAIR_MODULE)

    def _driver_health(self) -> None:
        """Checks only the driver can fail (its health()): on a chassis whose
        EC has a host-control switch, whether the EC is listening at all."""
        if self._driver is None or not self._hw.driver_bound():
            return
        for c in self._driver.health():
            self._add(c.name, c.ok, c.detail, c.remedy,
                      repair=REPAIR_RELOAD if c.reload_fixes and not self._pending else None,
                      needs_root=c.needs_root)

    def _required_modules(self) -> None:
        """The other modules the chassis needs: "missing" has two causes and
        only one of them is something this application can fix."""
        for mod in (self._driver.requires() if self._driver is not None else []):
            if os.path.isdir(os.path.join("/sys/module", mod.replace("-", "_"))):
                self._add(f"{mod} loaded", True, "present")
                continue
            r = _quiet(["modinfo", mod])
            if r is not None and r.returncode == 0:
                self._add(f"{mod} loaded", False, "installed but not loaded",
                          "The module is present, it just is not loaded yet.",
                          repair=REPAIR_MODPROBE)
            else:
                self._add(f"{mod} loaded", False, "not installed",
                          f"The {self._driver.module} chassis needs it to reach its hardware. "
                          "Install " + _module_hint(mod))

    def _running_as_root(self) -> None:
        self._add("running as root", self._root, "yes" if self._root else "no",
                  None if self._root else
                  "EC reads/writes and keyboard RGB need root. Start the daemon with sudo, "
                  "or launch the desktop app which asks for authentication.")

    def _readers(self) -> None:
        """Sensors and battery modes, as the machine (or, unidentified, its
        driver) offers them."""
        from engine.core.hardware import reader
        h = reader("sensors") is not None
        self._add("hwmon sensors", h, "present" if h else "absent",
                  None if h else "Follows from the driver not being bound -- fix that first.")
        self._charge_modes(reader("charge_modes") is not None)

    def _charge_modes(self, there: bool) -> None:
        """The charging modes: absent is a failure unless the machine's
        config withholds them (its firmware ignores them), which is as
        measured, not broken."""
        m = machine.get()
        if not there and m is not None and m.withholds("charge_modes"):
            self._add("battery charge modes", True, "not on this machine",
                      m.unavailable("charge_modes"), optional=True)
            return
        why = m.unavailable("charge_modes") if m is not None else \
            "Follows from the driver not being bound."
        self._add("battery charge modes", there, "available" if there else "absent",
                  None if there else why)

    def _lighting(self) -> None:
        """The RGB transports: the keyboard's and the lightbar's."""
        try:
            from engine.lighting import rgb
            kb_ok, kb_why = rgb.keyboard_available()
            cb_ok, cb_why = rgb.lightbar_available()
        except Exception as e:                       # noqa: BLE001 -- a check, never fatal
            kb_ok, kb_why, cb_ok, cb_why = False, str(e), False, str(e)
        self._add("keyboard RGB (ITE 8291)", kb_ok, kb_why or "connected",
                  None if kb_ok else
                  "Keyboard lighting only. If this names a version, ite8291r3-ctl changed "
                  "its API -- 0.3 and 0.4 are supported.", needs_root=True)
        bar = machine.peripherals().lightbar
        self._add(f"lightbar: {bar}" if bar is not None else "lightbar", cb_ok,
                  cb_why or "found", None if cb_ok else "Lightbar lighting only.",
                  needs_root=True)

    def _dock(self) -> None:
        """bleak, asked the way the server asks it (DESIGN.md §4.4), and the
        cooling dock: optional hardware, so its absence is never a failure. Its
        link is in the server, so the server is asked."""
        from engine.support.deps import check
        bleak = check("bleak")
        self._add("bleak (cooling dock)", bleak["ok"] is True, bleak["detail"],
                  bleak["remedy"], optional=True, needs_root=True)
        dock = server_get("/api/dock")
        if dock is None:
            detail = "openchassis-server not running"
        elif dock.get("present"):
            detail = f"connected at {dock.get('address')}"
        elif dock.get("running"):
            detail = f"looking, not connected -- {dock.get('last_error') or 'no dock in range'}"
        else:
            detail = f"no link: {dock.get('error')}"
        self._add("cooling dock", True, detail, optional=True)
