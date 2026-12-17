# SPDX-License-Identifier: MIT
"""HydroControl installer -- the steps that are the same on every distribution.

    make check      verify prerequisites, change nothing
    make install    full install (as root; the Makefile asks for sudo)
    make repair     fix what doctor finds broken -- see repair.py

Installs the kernel driver through DKMS when this machine needs one the stock
driver lacks (driver_package.py), loads it and acpi_call at boot, the systemd units that re-apply EC settings after every
power cycle, the desktop app, and -- where the user's shell has them -- the
DankMaterialShell plugin and the matugen palette. What a distribution calls things comes
from its Platform (platform.py), chosen here from /etc/os-release.

Root never runs the checkout. `make install` first copies it to
/opt/hydrocontrol (deploy.py), owned by root and writable by nobody else, and
everything it installs runs that copy: whatever can write to a checkout in
your home could otherwise change what root runs at the next restart. Run it
again after every `git pull` -- that one command is the update.
"""

from __future__ import annotations

import argparse
import fnmatch
import glob
import importlib
import os
import pwd
import re
import shutil
import subprocess
import sys

from .platform import Abort, Platform, bad, ok, os_release, red, step, warn

# The checkout (or bundle) this package lives in: what gets deployed, and
# where the driver's sources are read from (DKMS copies them to /usr/src).
DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The tree the installed system runs: the deployed copy once deploy_tree()
# has run (a full install), this one before it (check, module, repair).
TREE = DIR
if DIR not in sys.path:
    sys.path.append(DIR)

from hydroc.support import deps, kmod  # noqa: E402
from hydroc.core import machine  # noqa: E402
from vendors.models import Variant  # noqa: E402
from . import deploy  # noqa: E402  (imports hydroc)

# Every platform module install.detect() may choose from.
PLATFORMS = ("arch", "fedora", "opensuse")

DMI = "/sys/class/dmi/id"
DKMS_NAME = "uniwill-laptop"
SYSTEMD = "/etc/systemd/system"
MODULES_LOAD = "/etc/modules-load.d"
# The distribution's Python, the one its packages (GTK, PyYAML, ...) are
# installed for. The units name it too. Never "python3" from PATH: in the
# owner's session that can be any venv, without them.
SYSTEM_PYTHON = "/usr/bin/python3"


# ── which distribution ───────────────────────────────────────────────────────

def platforms() -> list[type[Platform]]:
    return [importlib.import_module(f".{m}", __package__).PLATFORM
            for m in PLATFORMS]


def detect(osr: dict | None = None, force: str | None = None) -> Platform:
    """The Platform for this distribution: an exact os-release ID beats an
    ID_LIKE match, and nothing recognised is the generic Platform."""
    osr = os_release() if osr is None else osr
    classes = platforms()
    if force:
        for cls in classes:
            if cls.key == force:
                return cls(osr)
        if force == Platform.key:
            return Platform(osr)
        raise Abort(f"unknown --distro {force!r}; one of: "
                    + ", ".join([c.key for c in classes] + [Platform.key]))
    best, score = Platform, 0
    for cls in classes:
        s = cls.claims(osr)
        if s > score:
            best, score = cls, s
    return best(osr)


# ── helpers ──────────────────────────────────────────────────────────────────

def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def tail(out: str, n: int = 15) -> str:
    return "\n".join(out.splitlines()[-n:])


def have(cmd: str) -> bool:
    return shutil.which(cmd) is not None


def modinfo_ok(name: str) -> bool:
    try:
        return run(["modinfo", name]).returncode == 0
    except OSError:
        return False


# ── 1. right machine? ────────────────────────────────────────────────────────
# EC register layouts differ between chassis. Writing one machine's addresses
# on a different board could set anything at all, so this is a hard stop. The
# answer comes from config/, through hydroc.core.machine -- the daemon's own -- so
# the installer and the daemon cannot disagree about what machine this is.
# By DMI alone: the chassis reading that confirms it needs acpi_call, which
# this installs. The daemon confirms it before writing anything.

# What the system Python needs to read the machine data in config/.
DATA_LIBRARIES = ["pyyaml", "jsonschema", "natsort"]


def check_hardware(plat: Platform, dmi_dir: str = DMI) -> Variant | None:
    step("Checking hardware")
    verdict = machine.by_dmi(dmi_dir)
    if verdict.config_error is not None:
        bad(verdict.why)
        hint = plat.missing_hint(DATA_LIBRARIES, os.uname().release)
        raise Abort(f"{verdict.config_error}\n"
                    "       The machine data needs these for the system Python:\n"
                    + "\n".join(f"         {line}" for line in hint))
    where = f"{verdict.vendor} / {verdict.shown}"
    if verdict.supported:
        ok(where)
        return verdict.variant
    if verdict.variant is None and os.environ.get("HYDROC_ASSUME_SUPPORTED") == "1":
        # Same escape hatch as the doctor, and just as loud. For blank DMI
        # after a firmware flash -- not for another chassis. The daemon
        # still writes nothing to a machine it can't identify.
        warn(f"{where} — NOT identified ({verdict.why}); proceeding on\n"
             "       HYDROC_ASSUME_SUPPORTED=1. If this is not one of the machines in\n"
             "       config/, stop now: EC register maps are specific to each chassis.")
        return None
    bad(f"{where}: {verdict.why}")
    raise Abort("HydroControl runs on the machines in config/ only. EC register\n"
                "       maps are specific to each chassis — running it elsewhere could write unknown\n"
                "       values to your embedded controller. Not proceeding. If you\n"
                "       have just flashed firmware, the DMI strings may need\n"
                "       re-stamping with the vendor's DMI tool.")


# ── 2. prerequisites ─────────────────────────────────────────────────────────

def check_system() -> None:
    """What no package can fix. Checked before anything is changed."""
    if os.path.exists("/run/ostree-booted"):
        raise Abort("this is an image-based system (ostree): /usr and the kernel's\n"
                    "       module tree are read-only, so DKMS cannot install the\n"
                    "       driver. HydroControl needs a conventional install.")
    if not os.path.isdir("/run/systemd/system"):
        raise Abort("systemd is not running. HydroControl's boot and resume\n"
                    "       units are systemd units; there is no other init support.")


def secure_boot_on() -> bool:
    try:
        return "enabled" in run(["mokutil", "--sb-state"], timeout=10).stdout.lower()
    except (OSError, subprocess.SubprocessError):
        return False


def check_prerequisites(plat: Platform) -> dict:
    """Report every prerequisite, then stop if any is missing.

    Returns {"bleak": bool} for the later steps."""
    step("Checking prerequisites")
    kernel = os.uname().release
    ok(f"{plat.pretty} ({plat.key}{'' if plat.tested else ', untested'})")
    needs: list[str] = []
    extra: list[str] = []

    if os.path.isdir(f"/lib/modules/{kernel}/build"):
        ok(f"kernel headers for {kernel}")
    else:
        bad(f"kernel headers for {kernel}")
        needs.append("headers")
    for tool in ("gcc", "make"):
        if have(tool):
            ok(tool)
        else:
            bad(tool)
            needs.append(tool)
    if sys.version_info >= (3, 10):
        ok(f"python {sys.version.split()[0]}")
    else:
        bad("python >= 3.10")
        needs.append("python")
    # DKMS builds the driver when a kernel is installed, before the initramfs;
    # there is no hand-built fallback to go stale. patch applies the hook.
    for tool in ("dkms", "patch"):
        if have(tool):
            ok(tool)
        else:
            bad(tool)
            needs.append(tool)

    # Installed, not merely loaded: an insmod'd acpi_call is gone after a
    # reboot, and the boot-time units need it back without anyone typing.
    if modinfo_ok("acpi_call"):
        ok("acpi_call module available")
    else:
        bad("acpi_call is loaded, but not installed -- it will be gone after a reboot"
            if os.path.exists("/proc/acpi/call") else "acpi_call not installed")
        extra.append(plat.acpi_call_hint())

    # tuxedo-drivers blacklists uniwill_laptop (so it is not autoloaded) and
    # binds its own ite_8291 / ite_8291_lb to the keyboard and chin bar,
    # which HydroControl drives from user space: the two fight over both, and
    # TUXEDO Control Center's daemon crashes when the keyboard is taken.
    if modinfo_ok("ite_8291") or modinfo_ok("tuxedo_keyboard"):
        warn("tuxedo-drivers is installed: it competes for the keyboard and chin bar RGB\n"
             "       and blacklists uniwill_laptop. Remove it (and TUXEDO Control Center) first.")

    if secure_boot_on():
        warn("Secure Boot is on: the kernel only loads signed modules. DKMS signs\n"
             "       with /var/lib/dkms/mok.pub, which must be enrolled once:\n"
             "         sudo mokutil --import /var/lib/dkms/mok.pub   (then reboot and confirm)")

    # Every dependency question goes through hydroc.support.deps, which probes in a
    # subprocess reproducing the daemon's environment (root, HOME=/root, no
    # PYTHONPATH) -- so this cannot drift from what the daemon can load.
    ite = deps.check("ite8291r3-ctl")
    if ite["unknown"]:
        warn(f"{ite['label']} -- not checked; re-run as root")
    elif ite["ok"]:
        ok(f"{ite['label']} {ite['detail']}")
    else:
        bad(f"{ite['label']} not found (keyboard RGB will be unavailable)")
        extra.append("ite8291r3-ctl:  sudo pipx install --global ite8291r3-ctl")
        if not have("pipx"):
            needs.append("pipx")

    _check_required(needs)

    # bleak drives the LPP cooling dock. Optional: most owners have no dock.
    bl = deps.check("bleak")
    if bl["unknown"]:
        warn(f"{bl['label']} -- not checked; re-run as root")
    elif bl["ok"]:
        ok(f"{bl['label']} {bl['detail']}")
    else:
        warn(f"{bl['label']} not importable by root -- LPP cooling dock control unavailable")
        for line in (bl["remedy"] or "").splitlines():
            warn(f"  {line}")

    if needs or extra:
        print("\nInstall these first:")
        if needs:
            for line in plat.missing_hint(needs, kernel):
                print(f"  {line}")
        for e in extra:
            print(f"  {e}")
        raise Abort("missing prerequisites")
    return {"bleak": bool(bl["ok"])}


# The Python packages HydroControl can't run without, by the deps check
# that finds each set: the daemon's HTTP server, and the command line.
REQUIRED = {"server": ["fastapi", "uvicorn"], "cli": ["typer"]}


def _check_required(needs: list[str]) -> None:
    """Check each REQUIRED set is importable by root; add the missing to `needs`."""
    for name, packages in REQUIRED.items():
        dep = deps.check(name)
        if dep["unknown"]:
            warn(f"{dep['label']} -- not checked; re-run as root")
        elif dep["ok"]:
            ok(f"{dep['label']}: {dep['detail']}")
        else:
            bad(f"{dep['label']} not importable by root")
            needs += packages


def require_root() -> None:
    if os.geteuid() != 0:
        raise Abort("run as root (make install asks for sudo itself)")


# ── 2b. the root-owned copy ──────────────────────────────────────────────────

def deploy_tree(src: str = DIR, dest: str = deploy.INSTALL_ROOT) -> str:
    """Copy `src` to `dest` (deploy.py) and make it what every later step
    installs. From the copy itself there is nothing to copy: it is used as
    it is, and an update has to come from a checkout."""
    global TREE
    step(f"Deploying to {dest}")
    if os.path.realpath(src) == os.path.realpath(dest):
        ok(f"running from the deployed copy in {dest}")
        warn("  nothing to copy; to update, run make install from your checkout")
    else:
        try:
            r = deploy.deploy(src, dest)
        except (deploy.DeployError, OSError) as e:
            raise Abort(f"could not deploy to {dest}: {e}") from None
        build = ""
        if r.stamp:
            build = f", build {r.stamp['commit']}" + (" (dirty)" if r.stamp["dirty"] else "")
        ok(f"{r.copied} files, root-owned{build} -- root runs this copy, not {src}")
        for s in r.skipped:
            warn(f"  skipped {s.path} ({s.why})")
        restart_running_server()
    TREE = dest
    return dest


# ── 3. kernel module ─────────────────────────────────────────────────────────
# The stock driver plus this machine's file in patches/, built by DKMS for
# every kernel (driver_package.py; docs/declarative-vendors.md, "The kernel
# driver"). Nothing is built when the stock driver already knows the machine.

def driver_package():
    """This machine's DKMS package, or None when the stock driver is all it
    needs (no machine file in patches/, or no variant matched)."""
    from vendors import loader
    from . import driver_package as dp
    try:
        config = loader.load()
    except loader.ConfigError as e:
        raise Abort(f"the machine data in config/ is broken:\n{e}") from None
    v = loader.detect().variant
    if v is None or v.driver_file is None:
        return None
    return dp.build(v, config.chassis[v.chassis], v.chassis, config.patches_dir)


def stock_binds(module: str = DKMS_NAME, dmi_dir: str = DMI) -> bool:
    """Does the module modprobe would load now match this machine's DMI?
    Asked once ours is removed, so it is the kernel's own."""
    try:
        with open(os.path.join(dmi_dir, "modalias")) as fh:
            modalias = fh.read().strip()
    except OSError:
        return False
    aliases = run(["modinfo", "-F", "alias", module]).stdout.split()
    return any(fnmatch.fnmatchcase(modalias, a) for a in aliases if a.startswith("dmi"))


def purge_manual_installs() -> None:
    """Hand-installed copies live in updates/ and shadow DKMS's updates/dkms/.
    A stale one from an older kernel makes modprobe fail on vermagic instead
    of falling through to a working module."""
    found = False
    for old in glob.glob("/lib/modules/*/updates/uniwill-laptop.ko*"):
        os.remove(old)
        warn(f"removed hand-installed module: {old}")
        found = True
    if found:
        run(["depmod", "-a"])


def dkms_registrations(status: str) -> list[tuple[str, str]]:
    """(name, version) of every uniwill-laptop registration in `dkms status`,
    including the misnamed "uniwill-laptop-1.0/hydroc16" the pacman hook made
    of an old hyphenated version -- which `dkms status -m` does not list."""
    out = set()
    for line in status.splitlines():
        nv = line.split(",", 1)[0].strip()
        if re.match(rf"^{re.escape(DKMS_NAME)}[^/]*/", nv):
            name, ver = nv.split("/", 1)
            out.add((name, ver))
    return sorted(out)


def remove_registrations() -> None:
    """Every previous registration and its source, this version's included:
    DKMS then puts the kernel's own module back."""
    for name, old in dkms_registrations(run(["dkms", "status"]).stdout):
        if run(["dkms", "remove", "-m", name, "-v", old, "--all"]).returncode == 0:
            warn(f"removed previous DKMS registration {name}/{old}")
    # Left in /usr/src, the pacman hook re-registers them on the next kernel
    # upgrade -- that is how the misnamed module came back.
    for old in glob.glob(f"/usr/src/{DKMS_NAME}-*"):
        if os.path.isdir(old):
            shutil.rmtree(old)
            warn(f"removed old DKMS source {old}")
    purge_manual_installs()


def header_kernels() -> list[str]:
    """Every installed kernel with headers, which DKMS can build for."""
    return sorted(kbuild.split("/")[3] for kbuild in glob.glob("/lib/modules/*/build")
                  if os.path.isdir(kbuild))


def dkms_installed(status: str, module: str, version: str) -> set[str]:
    """The kernels `dkms status` has module/version installed for."""
    out = set()
    for line in status.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 3 and parts[0] == f"{module}/{version}" \
                and ": installed" in line:
            out.add(parts[1])
    return out


def loaded_out_of_tree(module: str = DKMS_NAME) -> bool:
    """Is `module` loaded, and from outside the kernel's tree (DKMS's)? The
    kernel taints with O for every out-of-tree module."""
    try:
        with open(f"/sys/module/{module.replace('-', '_')}/taint") as fh:
            return "O" in fh.read()
    except OSError:
        return False


def install_package(pkg, kernels: list[str] | None = None) -> bool:
    """Stage, add and build `pkg` for `kernels` (every one with headers when
    None, adding it to DKMS first). Whether the running kernel's was built."""
    from . import driver_package as dp
    if kernels is None:
        dst = dp.stage(pkg)
        ok(f"{pkg.machine} staged in {dst}")
        r = run(["dkms", "add", "-m", pkg.module, "-v", pkg.version])
        if r.returncode != 0:
            print(tail(r.stdout + r.stderr))
            raise Abort("DKMS add failed — output above")
        # Every installed kernel with headers, not only the running one:
        # otherwise LTS and alternate kernels have no module until a hook
        # next runs for them.
        kernels = header_kernels()

    # Each build fetches the stock source at its own kernel's tag.
    kernel = os.uname().release
    for kver in kernels:
        b = run(["dkms", "build", "-m", pkg.module, "-v", pkg.version, "-k", kver])
        i = (run(["dkms", "install", "-m", pkg.module, "-v", pkg.version, "-k", kver,
                  "--force"])
             if b.returncode == 0 else None)
        if i is not None and i.returncode == 0:
            ok(f"built and installed for {kver}")
        elif kver == kernel:
            print(tail(b.stdout + b.stderr + (i.stdout + i.stderr if i else "")))
            raise Abort("DKMS build for the running kernel failed — output above")
        else:
            warn(f"DKMS build for {kver} failed (not the running kernel; continuing)")
    ok("DKMS rebuilds it whenever a kernel is installed")
    return kernel in kernels


def _already_built(pkg) -> list[str] | None:
    """The kernels `pkg` still needs building for, when this exact version
    is the only registration and its source is staged; None when it isn't,
    and everything has to be done again. The version is a hash of the
    package, so an unchanged package is the same version."""
    status = run(["dkms", "status"]).stdout
    if dkms_registrations(status) != [(pkg.module, pkg.version)] \
            or not os.path.isdir(pkg.src):
        return None
    have = dkms_installed(status, pkg.module, pkg.version)
    return [k for k in header_kernels() if k not in have]


def install_module(rebuild: bool = False) -> None:
    """`rebuild`: remove and build everything even when it's up to date, as
    repair does and `make install REBUILD=1` asks. Without it an unchanged
    package is left as it is, built only for kernels that lack it, and the
    module is reloaded only when what's loaded isn't it."""
    step("Installing the kernel driver")
    if not have("dkms"):
        raise Abort("dkms is needed to build the driver (make check lists it)")
    pkg = driver_package()
    missing = None if (pkg is None or rebuild) else _already_built(pkg)
    built_running = True
    if missing is not None:
        # Up to date: the upstream check (stock_binds) needs ours removed
        # first, so it waits for a package that changed, or REBUILD=1.
        purge_manual_installs()
        if missing:
            built_running = install_package(pkg, missing)
        else:
            ok(f"{pkg.module} {pkg.version} is already built for every kernel; "
               f"nothing to rebuild (REBUILD=1 forces it)")
            built_running = False
    else:
        remove_registrations()
        if pkg is None:
            ok(f"no machine file in patches/ for this machine: the kernel's own {DKMS_NAME}")
        elif stock_binds(pkg.module):
            ok(f"the kernel's own {pkg.module} already knows this machine; nothing to build")
            warn(f"{pkg.machine} is upstream now, and can be deleted")
        else:
            install_package(pkg)

    if pkg is not None and not built_running and loaded_out_of_tree():
        ok(f"{DKMS_NAME} is loaded from DKMS already; not reloaded")
        _load_at_boot()
        return

    # Never unload without a file to load back -- see hydroc/support/kmod.py. A kernel
    # upgrade since boot removes the running kernel's module tree, and the
    # unload would succeed where the reload could not.
    safe, why = kmod.safe_to_reload(DKMS_NAME)
    if not safe:
        raise Abort(f"{why}\n       Reboot onto the current kernel, then run this again.")
    run(["modprobe", "-r", DKMS_NAME])
    r = run(["modprobe", DKMS_NAME])
    if r.returncode != 0:
        raise Abort("module installed but would not load — see: dmesg | tail")
    ok("loaded from " + (run(["modinfo", "-n", DKMS_NAME]).stdout.strip() or "?"))
    _load_at_boot()


def _load_at_boot() -> None:
    os.makedirs(MODULES_LOAD, exist_ok=True)
    for name, conf in (("uniwill-laptop", "uniwill.conf"), ("acpi_call", "acpi_call.conf")):
        with open(os.path.join(MODULES_LOAD, conf), "w") as fh:
            fh.write(name + "\n")
    ok("will load at boot")


# ── 4. systemd units ─────────────────────────────────────────────────────────

def render_unit(name: str, tree: str | None = None) -> str:
    """A unit from install/systemd/, pointed at `tree` (the deployed copy)."""
    tree = tree or TREE
    with open(os.path.join(tree, "install", "systemd", f"{name}.service")) as fh:
        return fh.read().replace("@INSTALL_DIR@", tree)


def stray_dropins(unit: str = "hydroc-server",
                  systemd: str | None = None, tree: str | None = None) -> list[str]:
    """Drop-ins that point `unit` at another tree. Before the installer
    deployed a copy itself, a drop-in repointing the unit was the way to
    get one; one that agrees is harmless, one that doesn't overrides the
    unit and puts root back on whatever it names."""
    tree, systemd = tree or TREE, systemd or SYSTEMD
    out = []
    for f in sorted(glob.glob(os.path.join(systemd, f"{unit}.service.d", "*.conf"))):
        try:
            with open(f, encoding="utf-8") as fh:
                lines = fh.read().splitlines()
        except OSError:
            continue
        if any(re.match(r"\s*(WorkingDirectory=|Environment=.*PYTHONPATH=)", ln)
               and tree not in ln for ln in lines):
            out.append(f)
    return out


def has_dock(variant: Variant | None) -> bool:
    """Does config/ give this machine's family a dock? Then its owners are
    the ones who might have one, and the sidecar is worth running: on any
    other machine it would exit at once."""
    return variant is not None and "dock" in variant.family_data


SERVICE = "hydroc-server"
# Units an older install put in: their work is now hydroc-server's own
# (hydroc.apply's apply service, hydroc.lpp.service's dock link).
RETIRED_UNITS = ("hydroc-apply", "hydroc-resume", "hydroc-lpp")


def retire_units() -> None:
    """Disable, stop and remove the old units. hydroc-lpp first of all: it
    holds the dock's link, which the server is about to take."""
    for u in RETIRED_UNITS:
        path = os.path.join(SYSTEMD, f"{u}.service")
        if not os.path.exists(path):
            continue
        run(["systemctl", "disable", "--now", f"{u}.service"])
        os.remove(path)
        ok(f"{u}.service removed -- hydroc-server does its work now")


def restart_running_server() -> None:
    """Restart the server if it is running, as soon as the new tree is in.

    A running server keeps the code it started with but reads config/ from
    disk as it goes: until it restarts, an old loader meets a new config
    and fails on every request -- for as long as the driver takes to build.
    try-restart leaves a server that isn't running alone; install_units()
    restarts it again at the end, on the new unit."""
    r = run(["systemctl", "try-restart", f"{SERVICE}.service"])
    if r.returncode == 0:
        ok(f"{SERVICE} restarted on the new copy (if it was running)")
    else:
        warn(f"  could not restart {SERVICE}: {tail(r.stderr or r.stdout, 3)}")


def install_units(bleak: bool, dock: bool = False) -> None:
    """One unit: hydroc-server, enabled at boot. It applies the saved
    settings at boot and after sleep, serves the app, and holds the dock's
    link, each a service in the one process (hydroc.core.services)."""
    step("Installing systemd units")
    retire_units()
    with open(os.path.join(SYSTEMD, f"{SERVICE}.service"), "w") as fh:
        fh.write(render_unit(SERVICE))
    ok(f"{SERVICE}.service")
    for f in stray_dropins(SERVICE):
        warn(f"{f} points {SERVICE} away from {TREE} -- remove it or fix it")
    run(["systemctl", "daemon-reload"])
    run(["systemctl", "enable", f"{SERVICE}.service"])
    # restart, not start: one already running loads the code once and keeps
    # the old code -- and the old model gating -- until it is restarted. A
    # restart the same boot doesn't apply the saved settings again.
    run(["systemctl", "restart", f"{SERVICE}.service"])
    ok("hydroc-server enabled and (re)started -- it serves the app and applies "
       "your settings at boot and after sleep")
    if dock and not bleak:
        warn("bleak isn't importable by root, so the cooling dock can't be "
             "controlled until it is")
    elif dock:
        ok("the cooling dock is looked for while it's on and in range")
        other = lpp_daemon_unit()
        if other:
            warn(f"LibreLPP's daemon is installed ({other}); two processes can't "
                 "hold the dock: systemctl --user disable --now lpp-daemon")


# Where a user unit can be: the user's own, then the system's.
USER_UNIT_DIRS = ("/etc/systemd/user", "/usr/local/lib/systemd/user",
                  "/usr/lib/systemd/user")


def lpp_daemon_unit() -> str | None:
    """LibreLPP's user unit, if it's installed for the user who ran sudo
    or for everyone. It would hold the dock's link."""
    user = invoking_user()
    dirs = ((os.path.join(user.pw_dir, ".config", "systemd", "user"),) if user else ())
    for d in (*dirs, *USER_UNIT_DIRS):
        path = os.path.join(d, "lpp-daemon.service")
        if os.path.exists(path):
            return path
    return None


# ── 4b. desktop application ──────────────────────────────────────────────────

LAUNCHER = """#!/bin/sh
# HydroControl: {what}. The UI is served by the daemon.
export PYTHONPATH="{dir}${{PYTHONPATH:+:$PYTHONPATH}}"
exec {python} -m {module} "$@"
"""
ICON_SRC = ("ui", "app", "icons", "hydrocontrol.svg")
ICON_DEST = "/usr/share/icons/hicolor/scalable/apps/hydrocontrol.svg"
TRAY_AUTOSTART = "/etc/xdg/autostart/hydrocontrol-tray.desktop"


def write_launcher(name: str, *, module: str, what: str) -> None:
    """/usr/local/bin/<name>: `module` run from the deployed copy."""
    path = os.path.join("/usr/local/bin", name)
    with open(path, "w") as fh:
        fh.write(LAUNCHER.format(dir=TREE, python=SYSTEM_PYTHON, module=module, what=what))
    os.chmod(path, 0o755)


def copy_file(src: tuple[str, ...], dest: str) -> None:
    """A file of the deployed copy to `dest`, readable by all."""
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copy(os.path.join(TREE, *src), dest)
    os.chmod(dest, 0o644)


def install_desktop(plat: Platform) -> None:
    step("Installing the desktop application")
    copy_file(ICON_SRC, ICON_DEST)
    if have("gtk-update-icon-cache"):
        run(["gtk-update-icon-cache", "-q", "-t", "/usr/share/icons/hicolor"])
    probe = ('import gi; gi.require_version("Gtk","4.0"); '
             'gi.require_version("WebKit","6.0")')
    if run([SYSTEM_PYTHON, "-c", probe]).returncode == 0:
        write_launcher("hydrocontrol", module="ui.app", what="the window")
        copy_file(("ui", "app", "hydrocontrol.desktop"),
                  "/usr/share/applications/hydrocontrol.desktop")
        if have("update-desktop-database"):
            run(["update-desktop-database", "/usr/share/applications"])
        ok("hydrocontrol launcher + application menu entry")
    else:
        warn("GTK4 / WebKitGTK 6.0 not available -- desktop app not installed")
        hint = plat.missing_hint(["gtk4", "webkit", "gobject"], os.uname().release)
        warn(f"  install them with:  {hint[0]}")
    install_tray(plat)
    install_display_unit()


def install_tray(plat: Platform) -> None:
    """The tray icon (ui/tray): its launcher, and an XDG autostart entry
    that puts it in the panel at each login. It needs only PyGObject's Gio:
    no toolkit, so it runs under any desktop whose panel hosts
    StatusNotifierItems."""
    probe = 'import gi; gi.require_version("Gio","2.0"); from gi.repository import Gio'
    if run([SYSTEM_PYTHON, "-c", probe]).returncode != 0:
        warn("PyGObject not available -- tray icon not installed")
        warn(f"  install it with:  {plat.missing_hint(['gobject'], os.uname().release)[0]}")
        return
    write_launcher("hydrocontrol-tray", module="ui.tray", what="the tray icon")
    copy_file(("ui", "tray", "hydrocontrol-tray.desktop"), TRAY_AUTOSTART)
    ok("hydrocontrol-tray: in the panel from the next login, or run hydrocontrol-tray now")


DISPLAY_UNIT = "/etc/systemd/user/hydroc-display.service"


def install_display_unit() -> None:
    """Display colour modes drive Hyprland's colour matrix: a USER unit,
    because it is a Wayland client in the session, started by the
    compositor's autostart. Without Hyprland it would only exit, so it
    isn't installed, and one an earlier install left is removed."""
    if not (have("Hyprland") or have("hyprland")):
        if os.path.exists(DISPLAY_UNIT):
            os.remove(DISPLAY_UNIT)
            ok("hydroc-display removed -- display colour modes need Hyprland, "
               "which isn't installed")
        return
    os.makedirs(os.path.dirname(DISPLAY_UNIT), exist_ok=True)
    with open(DISPLAY_UNIT, "w") as fh:
        fh.write(render_unit("hydroc-display"))
    ok("hydroc-display user unit installed (display colour modes, Hyprland)")
    warn("  start it from your Hyprland autostart:  systemctl --user start hydroc-display")
    warn("  already running? pick up the new unit:   systemctl --user daemon-reload")


# ── 4c. shell plugins ────────────────────────────────────────────────────────
#
# Optional, and only for a shell the user already runs: each goes into the
# config of the user who ran sudo, and is skipped in silence when that shell's
# config isn't there. Both point into the deployed copy, like the launcher.

def plugins_dir() -> str:
    return os.path.join(TREE, "ui", "app", "plugins")
DMS_PLUGIN_ID = "hydroControl"                   # plugin.json's "id"
MATUGEN_TABLE = "templates.hydrocontrol"


def invoking_user() -> pwd.struct_passwd | None:
    """The user who ran sudo. A plugin belongs in their config, not root's."""
    name = os.environ.get("SUDO_USER")
    if not name or name == "root":
        return None
    try:
        return pwd.getpwnam(name)
    except KeyError:
        return None


def link_dms_plugin(config: str, uid: int, gid: int) -> str:
    """Link ui/app/plugins/dms into DankMaterialShell's plugins.

    "absent" (no DMS), "present", "linked", or "occupied" (a real directory
    of the user's own is there, and is theirs to replace). A link to anywhere
    else is an older checkout's, and is replaced.
    """
    dms = os.path.join(config, "DankMaterialShell")
    if not os.path.isdir(dms):
        return "absent"
    target = os.path.join(plugins_dir(), "dms")
    plugins = os.path.join(dms, "plugins")
    link = os.path.join(plugins, DMS_PLUGIN_ID)
    if os.path.islink(link):
        if os.path.realpath(link) == os.path.realpath(target):
            return "present"
        os.unlink(link)
    elif os.path.exists(link):
        return "occupied"
    if not os.path.isdir(plugins):
        os.mkdir(plugins)
        os.chown(plugins, uid, gid)
    os.symlink(target, link)
    os.lchown(link, uid, gid)
    return "linked"


def register_matugen_template(home: str, uid: int, gid: int) -> str:
    """Add the palette template to the user's matugen config.

    "absent" (no matugen config, and neither matugen nor DMS to want one),
    "present", "updated" (the table named another checkout's template), or
    "registered". matugen wants absolute paths; the output is where the
    desktop app looks (ui.app.desktop.palette_path).
    """
    config = os.path.join(home, ".config")
    path = os.path.join(config, "matugen", "config.toml")
    template = os.path.join(plugins_dir(), "matugen", "hydrocontrol.css")
    if not os.path.isfile(path):
        if not (have("matugen") or os.path.isdir(os.path.join(config, "DankMaterialShell"))):
            return "absent"
        made = [d for d in (os.path.join(config), os.path.join(config, "matugen"))
                if not os.path.isdir(d)]
        for d in made:
            os.mkdir(d)
            os.chown(d, uid, gid)
        with open(path, "w") as fh:
            fh.write("[config]\n")
        os.chown(path, uid, gid)
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    table = re.search(rf"^\[{re.escape(MATUGEN_TABLE)}\][^\[]*", text, re.M)
    if table:
        body = table.group(0)
        new = re.sub(r"^input_path\s*=.*$", f"input_path = '{template}'", body, flags=re.M)
        if new == body:
            return "present"
        with open(path, "w", encoding="utf-8") as fh:      # keeps the user's ownership
            fh.write(text[:table.start()] + new + text[table.end():])
        return "updated"
    block = (f"\n# HydroControl's palette, added by its installer (ui/app/plugins/matugen)\n"
             f"[{MATUGEN_TABLE}]\n"
             f"input_path = '{template}'\n"
             f"output_path = '{os.path.join(config, 'hydroc', 'palette.css')}'\n")
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(block if text.endswith("\n") or not text else "\n" + block)
    return "registered"


def install_shell_plugins(user: pwd.struct_passwd | None = None) -> None:
    user = user or invoking_user()
    if user is None:
        return
    step("Shell plugins")
    config = os.path.join(user.pw_dir, ".config")
    dms = link_dms_plugin(config, user.pw_uid, user.pw_gid)
    if dms in ("linked", "present"):
        ok(f"DankMaterialShell plugin {dms}"
           + (": enable it with  dms ipc call plugins enable hydroControl,"
              " then add HydroControl to the bar" if dms == "linked" else ""))
    elif dms == "occupied":
        warn(f"{os.path.join(config, 'DankMaterialShell', 'plugins', DMS_PLUGIN_ID)} "
             "is a directory of your own -- left alone")
    pal = register_matugen_template(user.pw_dir, user.pw_uid, user.pw_gid)
    if pal != "absent":
        ok(f"matugen palette template {pal} (applies at your next wallpaper change)")
    if dms == "absent" and pal == "absent":
        ok("no DankMaterialShell or matugen config -- nothing to add")


# ── 5. verify ────────────────────────────────────────────────────────────────

def doctor() -> int:
    """doctor is the real verdict: it checks what the installer cannot, like
    whether the module actually bound and whether both RGB devices answer."""
    return subprocess.run([sys.executable, "-m", "hydroc.cli", "doctor"],
                          cwd=TREE).returncode


# ── entry ────────────────────────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="make", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", nargs="?", default="install",
                    choices=("install", "check", "module", "repair"))
    ap.add_argument("--distro", help="skip detection: arch, fedora, opensuse, generic")
    ap.add_argument("--rebuild", action="store_true",
                    help="rebuild the driver even when it's up to date")
    args = ap.parse_args(argv)

    try:
        plat = detect(force=args.distro)
        if args.action == "repair":
            from . import repair
            return repair.main(plat)

        variant = check_hardware(plat)
        check_system()
        prereq = check_prerequisites(plat)
        if args.action == "check":
            step("Check only — nothing changed.")
            return 0

        require_root()
        if args.action == "install":
            deploy_tree()
        install_module(rebuild=args.rebuild)
        if args.action == "module":
            step("Module only — done.")
            return 0

        install_units(prereq["bleak"], has_dock(variant))
        install_desktop(plat)
        install_shell_plugins()

        step("Verifying")
        failed = doctor() != 0
        if failed:
            warn("install finished, but doctor reported failures -- see above.")
            warn("the app will start; the features behind those checks will not work.")
            return 1
        ok("all checks passed")
        return 0
    except Abort as e:
        print(f"\n{red('Aborted:')} {e.why}", file=sys.stderr)
        return 1
