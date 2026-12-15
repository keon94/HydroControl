# SPDX-License-Identifier: MIT
"""HydroControl installer -- the steps that are the same on every distribution.

    make check      verify prerequisites, change nothing
    make install    full install (as root; the Makefile asks for sudo)
    make repair     fix what doctor finds broken -- see repair.py

Installs the patched uniwill-laptop kernel module through DKMS, loads it and
acpi_call at boot, the systemd units that re-apply EC settings after every
power cycle, and the desktop app. What a distribution calls things comes
from its Platform (platform.py), chosen here from /etc/os-release.
"""

from __future__ import annotations

import argparse
import glob
import importlib
import os
import re
import shutil
import subprocess
import sys

from .platform import Abort, Platform, bad, ok, os_release, red, step, warn

# The checkout (or bundle) this package lives in. The units and the launcher
# point here, and the module sources are copied from here.
DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if DIR not in sys.path:
    sys.path.append(DIR)

from hydroc import deps, kmod, model  # noqa: E402

# Every platform module install.detect() may choose from.
PLATFORMS = ("arch", "fedora", "opensuse")

DMI = "/sys/class/dmi/id"
DKMS_NAME = "uniwill-laptop"
MODULE_SRC = ("uniwill-acpi.c", "uniwill-wmi.c", "uniwill-wmi.h", "Makefile",
              "dkms.conf")
SYSTEMD = "/etc/systemd/system"
MODULES_LOAD = "/etc/modules-load.d"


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
# EC register layouts differ between chassis. Writing HYDROC-16 addresses on a
# different board could set anything at all, so this is a hard stop. The
# answer comes from hydroc.model -- the daemon's own -- so the installer and
# the daemon cannot disagree about what machine this is.

def check_hardware(dmi_dir: str = DMI) -> model.Model | None:
    step("Checking hardware")

    def read(field):
        try:
            with open(os.path.join(dmi_dir, field)) as fh:
                return fh.readline().strip()
        except OSError:
            return ""

    vendor = read("sys_vendor") or "unknown"
    ids = [read(f) for f in ("board_name", "product_name", "product_sku")]
    named = [v for v in ids if v.upper().startswith("HYDROC-16")]
    board = (named[-1] if named else next((v for v in ids if v), "unknown"))
    gen, _ = model.from_dmi(read=read)

    if model.vendor_ok(vendor) and named:
        ok(f"{vendor} / {board}" + (f" ({gen.key.upper()})" if gen else ""))
        if gen is model.G2:
            # Same EC interface, different register map (hydroc/model.py).
            # The daemon reads the EC on a G2 but writes nothing to it until
            # each control has been verified on one.
            warn("HYDROC-16 G2: EC controls (power limits, fans, modes) are\n"
                 "       read-only on this generation for now.")
        return gen
    if os.environ.get("HYDROC_ASSUME_SUPPORTED") == "1":
        # Same escape hatch as the daemon, and just as loud. For blank DMI
        # after a firmware flash -- not for another chassis.
        warn(f"{vendor} / {board} — NOT identified as a HYDROC-16; proceeding on\n"
             "       HYDROC_ASSUME_SUPPORTED=1. If this is not a HYDROC-16, stop now:\n"
             "       its EC register map is specific to this chassis.")
        return None
    bad(f"{vendor} / {board}")
    raise Abort("HydroControl is only validated on the Eluktronics HYDROC-16 G1\n"
                "       (and the G2, with its EC controls read-only).\n"
                "       Its EC register map is specific to this chassis — running it\n"
                "       elsewhere could write unknown values to your embedded\n"
                "       controller. Not proceeding. If you have just flashed firmware,\n"
                "       the DMI strings may need re-stamping with the vendor's DMI tool.")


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
    if have("dkms"):
        ok("dkms")
    else:
        warn("dkms not found — the module will be built by hand, and must be\n"
             "       rebuilt after every kernel update (make repair)")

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

    # Every dependency question goes through hydroc.deps, which probes in a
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


def require_root() -> None:
    if os.geteuid() != 0:
        raise Abort("run as root (make install asks for sudo itself)")


# ── 3. kernel module ─────────────────────────────────────────────────────────
# DKMS is strongly preferred: without it the module must be rebuilt by hand
# after every kernel update, and the failure is silent -- it presents as
# "hwmon is down", not "your module was rejected on vermagic".

def dkms_version(src: str = os.path.join(DIR, "uniwill-laptop")) -> str:
    """PACKAGE_VERSION from dkms.conf -- one source of truth, two copies drift."""
    try:
        with open(os.path.join(src, "dkms.conf")) as fh:
            m = re.search(r'^PACKAGE_VERSION="(.*)"$', fh.read(), re.M)
    except OSError:
        m = None
    if not m or not m.group(1):
        raise Abort("no PACKAGE_VERSION in uniwill-laptop/dkms.conf")
    ver = m.group(1)
    # Arch's pacman DKMS hook recovers name and version from
    # /usr/src/<name>-<version> by splitting at the LAST hyphen.
    # "1.0-hydroc16" made it register a second module, "uniwill-laptop-1.0"
    # version "hydroc16", on the next kernel upgrade.
    if "-" in ver:
        raise Abort(f"dkms.conf PACKAGE_VERSION {ver!r} contains a hyphen; the\n"
                    "       pacman DKMS hook would misread the module name. Use dots.")
    return ver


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


def install_module_dkms(ver: str) -> None:
    step("Installing kernel module via DKMS")
    kernel = os.uname().release

    # Drop every previous registration, this version included (reinstalls).
    for name, old in dkms_registrations(run(["dkms", "status"]).stdout):
        if run(["dkms", "remove", "-m", name, "-v", old, "--all"]).returncode == 0:
            warn(f"removed previous DKMS registration {name}/{old}")
    # Their sources too. Left in /usr/src, the hook re-registers them on the
    # next kernel upgrade -- that is how the misnamed module came back.
    for old in glob.glob(f"/usr/src/{DKMS_NAME}-*"):
        if os.path.isdir(old):
            shutil.rmtree(old)
            warn(f"removed old DKMS source {old}")
    purge_manual_installs()

    dst = f"/usr/src/{DKMS_NAME}-{ver}"
    os.makedirs(dst, exist_ok=True)
    for f in MODULE_SRC:
        shutil.copy2(os.path.join(DIR, "uniwill-laptop", f), dst)
    ok(f"sources staged in {dst}")

    r = run(["dkms", "add", "-m", DKMS_NAME, "-v", ver])
    if r.returncode != 0:
        print(tail(r.stdout + r.stderr))
        raise Abort("DKMS add failed — output above")

    # Every installed kernel with headers, not only the running one: otherwise
    # LTS and alternate kernels have no module until a hook next runs for them.
    for kbuild in sorted(glob.glob("/lib/modules/*/build")):
        if not os.path.isdir(kbuild):
            continue
        kver = kbuild.split("/")[3]
        b = run(["dkms", "build", "-m", DKMS_NAME, "-v", ver, "-k", kver])
        i = (run(["dkms", "install", "-m", DKMS_NAME, "-v", ver, "-k", kver, "--force"])
             if b.returncode == 0 else None)
        if i is not None and i.returncode == 0:
            ok(f"built and installed for {kver}")
        elif kver == kernel:
            print(tail(b.stdout + b.stderr + (i.stdout + i.stderr if i else "")))
            raise Abort("DKMS build for the running kernel failed — output above")
        else:
            warn(f"DKMS build for {kver} failed (not the running kernel; continuing)")
    ok("will rebuild automatically on every kernel update")


def install_module_manual() -> None:
    kernel = os.uname().release
    warn("dkms not found — falling back to a manual build")
    warn("the module will need rebuilding after each kernel update:  make repair")
    step(f"Building uniwill-laptop for {kernel}")
    src = os.path.join(DIR, "uniwill-laptop")
    run(["make", "clean"], cwd=src)
    r = run(["make"], cwd=src)
    if r.returncode != 0:
        print(tail(r.stdout + r.stderr))
        raise Abort("module build failed — run 'make' in uniwill-laptop/ to see why")
    built = next((line.split()[1] for line in
                  run(["modinfo", os.path.join(src, "uniwill-laptop.ko")]).stdout.splitlines()
                  if line.startswith("vermagic:")), "?")
    if built != kernel:
        raise Abort(f"built for {built} but running {kernel}")
    ok(f"built, vermagic {built}")
    purge_manual_installs()
    run(["make", "-C", f"/lib/modules/{kernel}/build", f"M={src}", "modules_install"])
    run(["depmod", "-a"])
    ok(f"installed to /lib/modules/{kernel}/updates/")


def install_module() -> None:
    ver = dkms_version()
    if have("dkms"):
        install_module_dkms(ver)
    else:
        install_module_manual()

    # Never unload without a file to load back -- see hydroc/kmod.py. A kernel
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

    os.makedirs(MODULES_LOAD, exist_ok=True)
    for name, conf in (("uniwill-laptop", "uniwill.conf"), ("acpi_call", "acpi_call.conf")):
        with open(os.path.join(MODULES_LOAD, conf), "w") as fh:
            fh.write(name + "\n")
    ok("will load at boot")


# ── 4. systemd units ─────────────────────────────────────────────────────────

def render_unit(name: str) -> str:
    with open(os.path.join(DIR, "hydroc", "systemd", f"{name}.service")) as fh:
        return fh.read().replace("@INSTALL_DIR@", DIR)


def install_units(bleak: bool) -> None:
    step("Installing systemd units")
    units = ["hydroc-apply", "hydroc-resume", "hydroc-server"]
    if bleak:
        units.append("hydroc-lpp")
    else:
        warn("hydroc-lpp.service skipped -- bleak not importable by root")
    for u in units:
        with open(os.path.join(SYSTEMD, f"{u}.service"), "w") as fh:
            fh.write(render_unit(u))
        ok(f"{u}.service")
    run(["systemctl", "daemon-reload"])
    for u in ("hydroc-apply.service", "hydroc-resume.service"):
        run(["systemctl", "enable", u])
    ok("enabled — EC settings will be re-applied at boot and after resume")
    # Installed but NOT enabled: the daemon has no job when nobody is looking
    # at the UI. The desktop app starts it through pkexec when opened.
    warn("hydroc-server installed but NOT enabled (the desktop app starts it on demand)")
    # The long-lived daemons load the code once. One already running keeps
    # the old code -- and the old model gating -- until it is restarted,
    # and the desktop app only starts it when it is NOT running. try-restart
    # restarts what runs and starts nothing. The oneshots are left alone:
    # hydroc-apply would write the saved settings again mid-install.
    for u in units:
        if u in ("hydroc-server", "hydroc-lpp"):
            run(["systemctl", "try-restart", f"{u}.service"])
    ok("a running hydroc-server / hydroc-lpp restarted onto the new code "
       "(reopen an open HydroControl window: the restart issues a new token)")


# ── 4b. desktop application ──────────────────────────────────────────────────

LAUNCHER = """#!/bin/sh
# HydroControl desktop app. The UI is served by the daemon; this is the window.
export PYTHONPATH="{dir}${{PYTHONPATH:+:$PYTHONPATH}}"
exec python3 -m hydroc.desktop "$@"
"""


def install_desktop(plat: Platform, bleak: bool) -> None:
    step("Installing the desktop application")
    probe = ('import gi; gi.require_version("Gtk","4.0"); '
             'gi.require_version("WebKit","6.0")')
    if run(["python3", "-c", probe]).returncode == 0:
        with open("/usr/local/bin/hydrocontrol", "w") as fh:
            fh.write(LAUNCHER.format(dir=DIR))
        os.chmod("/usr/local/bin/hydrocontrol", 0o755)
        os.makedirs("/usr/share/applications", exist_ok=True)
        shutil.copy(os.path.join(DIR, "hydroc", "desktop_files", "hydrocontrol.desktop"),
                    "/usr/share/applications/hydrocontrol.desktop")
        os.chmod("/usr/share/applications/hydrocontrol.desktop", 0o644)
        if have("update-desktop-database"):
            run(["update-desktop-database", "/usr/share/applications"])
        ok("hydrocontrol launcher + application menu entry")
    else:
        warn("GTK4 / WebKitGTK 6.0 not available -- desktop app not installed")
        hint = plat.missing_hint(["gtk4", "webkit", "gobject"], os.uname().release)
        warn(f"  install them with:  {hint[0]}")

    if bleak:
        # Not enabled automatically: it holds a BLE connection, and on a
        # machine with no dock that is a scan loop nobody asked for.
        warn("hydroc-lpp installed but NOT enabled. If you have the LPP dock:")
        warn("  sudo systemctl enable --now hydroc-lpp")
        warn("  (stop LibreLPP first if you use it: systemctl --user disable --now lpp-daemon)")

    # Display colour modes: a USER unit, because it is a Wayland client in
    # the session. Nothing starts it until the compositor's autostart does.
    os.makedirs("/etc/systemd/user", exist_ok=True)
    with open("/etc/systemd/user/hydroc-display.service", "w") as fh:
        fh.write(render_unit("hydroc-display"))
    ok("hydroc-display user unit installed (display colour modes, Hyprland)")
    warn("  start it from your Hyprland autostart:  systemctl --user start hydroc-display")


# ── 5. verify ────────────────────────────────────────────────────────────────

def doctor() -> int:
    """doctor is the real verdict: it checks what the installer cannot, like
    whether the module actually bound and whether both RGB devices answer."""
    return subprocess.run([sys.executable, "-m", "hydroc.cli", "doctor"],
                          cwd=DIR).returncode


# ── entry ────────────────────────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="make", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", nargs="?", default="install",
                    choices=("install", "check", "module", "repair"))
    ap.add_argument("--distro", help="skip detection: arch, fedora, opensuse, generic")
    args = ap.parse_args(argv)

    try:
        plat = detect(force=args.distro)
        if args.action == "repair":
            from . import repair
            return repair.main(plat)

        check_hardware()
        check_system()
        prereq = check_prerequisites(plat)
        if args.action == "check":
            step("Check only — nothing changed.")
            return 0

        require_root()
        install_module()
        if args.action == "module":
            step("Module only — done.")
            return 0

        install_units(prereq["bleak"])
        install_desktop(plat, prereq["bleak"])

        step("Verifying")
        failed = doctor() != 0
        print(f"\n{'Next:'}\n\n  hydrocontrol            (the app, from your menu)\n"
              f"  or: cd {DIR} && sudo python3 -m hydroc.server\n"
              "      then open http://127.0.0.1:8781\n")
        if failed:
            warn("install finished, but doctor reported failures -- see above.")
            warn("the app will start; the features behind those checks will not work.")
            return 1
        ok("all checks passed")
        return 0
    except Abort as e:
        print(f"\n{red('Aborted:')} {e.why}", file=sys.stderr)
        return 1
