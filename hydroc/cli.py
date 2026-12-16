# SPDX-License-Identifier: MIT
"""
hydroc.cli — inspect and apply persistent hardware state.

    python3 -m hydroc.cli status              what is available
    python3 -m hydroc.cli state               actual hardware state
    python3 -m hydroc.cli telemetry           live readings
    python3 -m hydroc.cli drift               hardware vs saved profile
    sudo python3 -m hydroc.cli apply          reconcile hardware to profile
    sudo python3 -m hydroc.cli apply --dry-run
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from hydroc.core import found, machine
from hydroc.core.hardware import Hardware

PROFILE_PATHS = ["/etc/hydroc/profile.json",
                 os.path.expanduser("~/.config/hydroc/profile.json")]

DEFAULT_PROFILE = {
    # One of the machine's own performance modes (its `modes`), which hands
    # it its own power limits, fan curve and LED colour. None leaves it be.
    # `Hardware.apply` drops the custom keys when a native mode is set.
    "native_mode": None,
    # What the physical profile button cycles. "native" walks the machine's
    # own modes, as it does under Windows, and the LED follows. "presets"
    # cycles ours, on a machine where presets can be written at all.
    "button_cycle": "native",
    # CPU power, GPU power and the fan curves, each the system's (True)
    # until the user takes it, on a machine that offers it. While True
    # nothing of it is written, so other software can drive it. The user's
    # values sit beside it (cpu_power_w, gpu_ctgp_offset, fan_curve_cpu and
    # fan_curve_gpu), kept for the next time the switch goes off.
    "cpu_power_system": True,
    "gpu_power_system": True,
    "fan_curve_system": True,
    # The machine's settings -- charge mode (a `charge_modes` id), charge
    # limit (percent), and its toggles by id -- are absent until the user
    # sets one: what a machine has is its own, and an absent key leaves the
    # hardware as it is.
    # Lock keys on the built-in keyboard: True / False, or None to leave them
    # to the desktop. Not EC state and never drift -- see hydroc/keyboard/lockkeys.py.
    "numlock_default": None,
    "capslock_default": None,
    # "keep" | "dim" | "off": keyboard and chin bar while unplugged. Applied by
    # hydroc-server on unplug, undone on plug-in -- see hydroc/battery/dimming.py.
    "battery_lighting": "keep",
    # "auto" | "on" | "off": the measured power-saving levers, engaged on unplug
    # by hydroc-server -- see hydroc/battery/powersaver.py. While engaged the lights
    # are off whatever battery_lighting says.
    "power_saver": "auto",
    # Chin bar. Volatile like the EC -- restored by `apply`, not by the bar.
    "chin_mode": "static",
    "chin_color": "#8CBF73",
    "chin_brightness": 100,
    "chin_speed": 5,
}


# Settings that were renamed. A profile written before the rename keeps the old
# key, and because nothing writes the old key back it becomes permanent phantom
# drift: the UI reports a difference no action can resolve.
LEGACY_KEYS = {"cpu_power_limit": "cpu_pl1"}


def migrate_profile(profile: dict) -> tuple[dict, bool]:
    """Fold renamed keys into their replacements. Returns (profile, changed)."""
    changed = False
    for old, new in LEGACY_KEYS.items():
        if old not in profile:
            continue
        if new not in profile and profile[old] is not None:
            profile[new] = profile[old]
        del profile[old]
        changed = True
    return profile, changed


def load_profile(path: str | None = None) -> tuple[dict, str]:
    for p in ([path] if path else PROFILE_PATHS):
        if p and os.path.exists(p):
            try:
                with open(p) as fh:
                    profile = json.load(fh)
            except (OSError, ValueError) as e:
                raise SystemExit(f"{p}: {e}")
            profile, changed = migrate_profile(profile)
            if changed:
                try:
                    save_profile(profile, p)     # heal the file in place
                except OSError:
                    pass                          # in-memory migration still applies
            return profile, p
    return dict(DEFAULT_PROFILE), "(built-in defaults)"


def save_profile(profile: dict, path: str | None = None) -> str:
    """Persist the profile. Returns the path written."""
    dest = path or PROFILE_PATHS[0]
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "w") as fh:
        json.dump(profile, fh, indent=2)
        fh.write("\n")
    return dest


# What a failed check means and what fixes it. `repair` names an action the app
# can actually perform; anything else the user has to do themselves.
#
# A system update breaking the daemon is the common case and it does not
# announce itself: the symptom is "hwmon is down", not "your kernel changed".
# Users should not have to know that re-running the installer is the fix, so
# these carry the remedy with them and the UI offers the button.
REPAIR_MODULE = "module"      # rebuild + reinstall the platform driver
REPAIR_MODPROBE = "modprobe"  # the module exists, it just is not loaded
REPAIR_RELOAD   = "reload"    # the module is bound but the EC is not listening


def _module_hint(name: str) -> str:
    """The installer's own advice for this distribution (install/), so doctor
    and `make check` say the same thing."""
    try:
        from install.install import detect
        return getattr(detect(), f"{name}_hint")()
    except Exception:                     # noqa: BLE001 -- a hint, never fatal
        return f"{name} (from your distribution, or from source with DKMS)"


def diagnose(hw) -> list[dict]:
    """Structured health checks, shared by `doctor` and /api/health.

    One diagnosis, two presentations -- so the UI can never disagree with the
    CLI about what is wrong or how to fix it.

    A system update breaking things does not announce itself: the symptom is
    "hwmon is down", not "your kernel changed". Users should not have to know
    that re-running the installer is the fix, so each check carries its own
    remedy and, where we can actually perform it, a `repair` action.
    """
    import glob
    import subprocess

    out: list[dict] = []

    am_root = os.geteuid() == 0

    def add(name, ok, detail, remedy=None, repair=None, optional=False,
            needs_root=False):
        # A check that cannot run without root is UNKNOWN when we are not root,
        # not FAILED. Reporting "keyboard RGB unavailable" to an unprivileged
        # caller is simply false -- the daemon runs as root and it works there.
        # Saying otherwise sends people chasing a package that is already
        # installed.
        unknown = bool(needs_root and not am_root and not ok)
        out.append({"name": name, "ok": bool(ok), "detail": detail,
                    "remedy": None if unknown else remedy,
                    "repair": None if unknown else repair,
                    "optional": optional, "unknown": unknown,
                    "needs_root": bool(needs_root)})

    # 1. right machine?
    #
    # Asked of config/, by DMI alone (machine.by_dmi): the doctor may not be
    # root, and the chassis reading that confirms it needs acpi_call. The
    # daemon still confirms it before writing anything, so a pass here
    # never means a write there.
    #
    # The hard stop this exists for is unchanged: EC register layouts differ
    # between chassis, and a machine config/ doesn't list is not one to
    # write. A variant config/ refuses (one with no base_firmware) fails too,
    # with the reason.
    #
    # An escape hatch for the one case DMI cannot cover: it comes back blank
    # after a firmware flash and has not been stamped yet. Deliberately an
    # environment variable and not a default, and it stays visible when used:
    # a check that reads as a clean pass while an override is holding it up
    # is how someone later believes the hardware was verified when it was
    # asserted. It chooses nothing: the daemon still writes nothing to a
    # machine it can't identify.
    verdict = machine.by_dmi()
    override = os.environ.get("HYDROC_ASSUME_SUPPORTED") == "1"
    unknown_machine = verdict.variant is None
    supported = verdict.supported or (override and unknown_machine)
    where = f"{verdict.vendor} / {verdict.shown}"
    if verdict.supported:
        detail = where
    elif verdict.variant is not None:
        detail = f"{where} — {verdict.why}"
    elif override:
        detail = (f"{where} — NOT identified ({verdict.why}); "
                  f"running on HYDROC_ASSUME_SUPPORTED=1")
    else:
        detail = f"this is {where}: {verdict.why}"
    if verdict.config_error is not None:
        detail = f"{verdict.why}: {verdict.config_error}"
    add("supported model", supported, detail,
        None if supported else
        "Install PyYAML and jsonschema 4.18 or later for the system Python "
        "(Fedora: python3-pyyaml python3-jsonschema; Arch: python-yaml "
        "python-jsonschema)." if verdict.config_error is not None else
        "HydroControl runs on the machines in config/ only. EC register "
        "layouts differ between chassis; do not run it elsewhere. If you have just flashed firmware and DMI is "
        "blank, re-stamp it with the vendor's DMI tool, or set "
        "HYDROC_ASSUME_SUPPORTED=1 if you are certain this is the right "
        "machine.")

    # 2. The chassis's kernel driver, built for the RUNNING kernel. Named by
    #    the machine's chassis (config/), found by DMI so this still runs on
    #    a machine that can't be identified yet. A chassis without one skips
    #    this whole section.
    running = os.uname().release
    drv = machine.driver()
    mod = drv.module if drv is not None else None
    kos = glob.glob(f"/lib/modules/{running}/**/{mod}.ko*", recursive=True) if mod else []
    vermagics = set()
    for ko in kos:
        try:
            r = subprocess.run(["modinfo", ko], capture_output=True,
                               text=True, timeout=5).stdout
            for line in r.splitlines():
                if line.startswith("vermagic:"):
                    vermagics.add(line.split()[1])
        except Exception:
            pass
    bound = hw.driver_bound()
    dkms_managed = False
    if mod:
        try:
            r = subprocess.run(["dkms", "status", "-m", mod],
                               capture_output=True, text=True, timeout=5).stdout
            dkms_managed = running in r
        except Exception:
            pass

    # 1b. Has a kernel upgrade removed the running kernel's modules? Nothing
    #     is broken while they stay resident, but nothing can be reloaded
    #     either, so the reload Repair below must not be offered.
    from hydroc.support import kmod
    from hydroc.support.kmod import reboot_pending, running_kernel
    _pending = reboot_pending()
    add("kernel module tree", not _pending,
        f"present for {running_kernel()}" if not _pending
        else f"MISSING for running kernel {running_kernel()}",
        None if not _pending else
        "The kernel package was upgraded since this kernel booted, so its "
        "modules are gone from disk. Nothing is broken yet -- the driver is "
        "still resident -- but it cannot be reloaded, and reload repairs are "
        "disabled, until you reboot.")

    label = f"{mod} bound"
    if mod is None:
        pass
    elif bound and dkms_managed:
        add(label, True, "driver attached, DKMS-managed")
    elif bound and _pending:
        # DKMS reports per-kernel, so while a reboot is pending it lists the
        # kernel we will boot next and not the one running. Reading that as
        # "not DKMS-managed" recommends a rebuild that is neither needed nor
        # possible -- confident wrong advice, the DESIGN.md §4.3 failure mode.
        add(label, True,
            "driver attached; DKMS has built for a newer kernel than the running one",
            "Not a fault. The kernel was upgraded since boot; reboot to load the "
            "module DKMS has already built. No rebuild is needed.")
    elif bound and kmod.in_tree(mod):
        # The kernel's own driver knows this machine: nothing to build, and
        # every future kernel ships it too.
        add(label, True, "driver attached, the kernel's own")
    elif bound:
        add(label, True,
            "driver attached, but NOT DKMS-managed",
            "It will break on the next kernel update. Repair registers it with "
            "DKMS so future updates rebuild it automatically.",
            repair=REPAIR_MODULE)
    elif vermagics and running not in vermagics:
        add(label, False,
            f"module was built for {sorted(vermagics)[0]}, running {running}",
            "The kernel changed and the module was not rebuilt for it. This is "
            "the usual cause of everything going quiet after a system update.",
            repair=REPAIR_MODULE)
    else:
        add(label, False, "not loaded",
            "The driver is not attached, so fans, temperatures, battery modes "
            "and platform toggles are all unavailable. After a kernel update "
            "installed offline, DKMS couldn't fetch the driver's source: "
            "Repair builds it now.",
            repair=REPAIR_MODULE)

    # 2b. Checks only the driver can fail (its health()): on a chassis whose
    #     EC has a host-control switch, whether the EC is listening at all.
    #     Everything else in this list can read healthy while it isn't.
    for c in (drv.health() if drv is not None and bound else []):
        add(c.name, c.ok, c.detail, c.remedy,
            repair=REPAIR_RELOAD if c.reload_fixes and not _pending else None,
            needs_root=c.needs_root)

    # 3. The other modules the chassis needs (its driver's requires()) --
    #    "missing" has two very different causes and only one of them is
    #    something this application can fix.
    for mod in (drv.requires() if drv is not None else []):
        if os.path.isdir(os.path.join("/sys/module", mod.replace("-", "_"))):
            add(f"{mod} loaded", True, "present")
            continue
        installed = False
        try:
            installed = subprocess.run(["modinfo", mod],
                                       capture_output=True,
                                       timeout=5).returncode == 0
        except Exception:
            pass
        if installed:
            add(f"{mod} loaded", False, "installed but not loaded",
                "The module is present, it just is not loaded yet.",
                repair=REPAIR_MODPROBE)
        else:
            add(f"{mod} loaded", False, "not installed",
                f"The {drv.module} chassis needs it to reach its hardware. "
                "Install " + _module_hint(mod))

    # 4. root
    root = os.geteuid() == 0
    add("running as root", root, "yes" if root else "no",
        None if root else
        "EC reads/writes and keyboard RGB need root. Start the daemon with sudo, "
        "or launch the desktop app which asks for authentication.")

    # 5. sensors and 6. battery modes, as the machine (or, unidentified, its
    #    driver) offers them.
    from hydroc.core.hardware import reader
    h = reader("sensors") is not None
    add("hwmon sensors", h, "present" if h else "absent",
        None if h else "Follows from the driver not being bound -- fix that first.")
    ct = reader("charge_modes") is not None
    add("battery charge modes", ct, "available" if ct else "absent",
        None if ct else "Follows from the driver not being bound.")

    # 7. RGB transports
    try:
        from hydroc.lighting import rgb
        kb_ok, kb_why = rgb.keyboard_available()
        cb_ok, cb_why = rgb.chinbar_available()
    except Exception as e:
        kb_ok, kb_why, cb_ok, cb_why = False, str(e), False, str(e)
    add("keyboard RGB (ITE 8291)", kb_ok,
        kb_why or "connected", None if kb_ok else
        "Keyboard lighting only. If this names a version, ite8291r3-ctl changed "
        "its API -- 0.3 and 0.4 are supported.", needs_root=True)
    bar = machine.peripherals().lightbar
    add(f"chin bar: {bar}" if bar is not None else "chin bar", cb_ok, cb_why or "found",
        None if cb_ok else "Chin bar lighting only.", needs_root=True)

    # 7b. bleak, asked the way the sidecar asks it. Importing it here would
    #     answer whether *this* process can load it, which is a different
    #     question with a different answer (DESIGN.md §4.4).
    from hydroc.support.deps import check as _dep_check
    _bleak = _dep_check("bleak")
    add("bleak (LPP cooling dock)", _bleak["ok"] is True, _bleak["detail"],
        _bleak["remedy"], optional=True, needs_root=True)

    # 8. LPP dock -- optional hardware, so absence is never a failure.
    try:
        from hydroc.server import lpp_call
        lppd = lpp_call({"op": "status"}, timeout=3.0)
    except Exception as e:
        lppd = {"running": False, "error": str(e)}
    if lppd.get("present"):
        add("LPP cooling dock", True, f"connected at {lppd.get('address')}",
            optional=True)
    elif lppd.get("running"):
        add("LPP cooling dock", True,
            f"daemon up, dock not connected -- "
            f"{lppd.get('last_error') or 'no dock in range'}", optional=True)
    else:
        add("LPP cooling dock", True, "hydroc-lpp not running", optional=True)

    return out


def doctor(hw) -> int:
    """Preflight: check every prerequisite and say what to do about each."""
    # First line names the code that produced everything below it, so a pasted
    # report is self-identifying.
    from hydroc.core.version import build_id
    print(f"  HydroControl {build_id()}\n")
    checks = diagnose(hw)
    width = max(len(c["name"]) for c in checks)
    bad = skipped = 0
    for c in checks:
        if c.get("unknown"):
            skipped += 1
            mark, detail = "SKIP", "needs root to check -- run with sudo"
        elif c["ok"]:
            mark, detail = "PASS", c["detail"]
        else:
            bad += 1
            mark, detail = "FAIL", c["detail"]
        print(f"  [{mark}] {c['name']:<{width}}  {detail}")
        if c.get("remedy"):
            print(f"         {c['remedy']}")

    print()
    if skipped:
        print(f"  {skipped} check(s) skipped -- they need root. "
              "Re-run with sudo for the full picture.")
    if bad == 0:
        print("  All checks passed. Start the UI with:")
        print("    hydrocontrol        (or: sudo python3 -m hydroc.server)")
    else:
        print(f"  {bad} check(s) failed -- see the note beside each.")
        if any(c.get("repair") for c in checks if not c["ok"]):
            print("  Most of these are fixed by:  make repair   (in the HydroControl folder)")
    return 0 if bad == 0 else 1


def fmt(d: dict) -> str:
    width = max((len(k) for k in d), default=0)
    return "\n".join(f"  {k:<{width}}  {v}" for k, v in d.items())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="hydroc")
    ap.add_argument("command",
                    choices=["status", "state", "telemetry", "drift",
                             "apply", "write-default-profile", "doctor",
                             "icc", "locks", "display"])
    ap.add_argument("args", nargs="*",
                    help="icc: status | fetch | apply | import FILE;  "
                         "locks: [num|caps on|off|default];  "
                         "display: [MODE] [key=value ...] [reset]")
    ap.add_argument("-p", "--profile", help="profile JSON path")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--reason", default="apply",
                    help="what triggered this apply (boot, resume, ...) -- "
                         "recorded with the pre-apply hardware capture")
    args = ap.parse_args(argv)

    if args.command == "icc":
        return icc_command(args.args, args.json)
    if args.command == "locks":
        return locks_command(args.args, args.profile, args.json)
    if args.command == "display":
        return display_command(args.args, args.json)

    hw = Hardware()

    if args.command == "doctor":
        return doctor(hw)

    if args.command == "status":
        st = hw.status()
        print(json.dumps(st, indent=2) if args.json else fmt(st))
        if not st["driver_loaded"]:
            print("\n  The platform driver is not bound. Fans, temps, battery\n"
                  "  modes and toggles are all unavailable until it loads.",
                  file=sys.stderr)
        if not st["ec_available"]:
            print(f"\n  Nothing will be written: {st['ec_error']}", file=sys.stderr)
        return 0

    if args.command == "telemetry":
        t = hw.telemetry()
        print(json.dumps(t, indent=2) if args.json else fmt(t))
        return 0

    if args.command == "state":
        s = hw.read_state()
        print(json.dumps(s, indent=2) if args.json else fmt(s))
        return 0

    profile, src = load_profile(args.profile)

    if args.command == "write-default-profile":
        dest = args.profile or PROFILE_PATHS[0]
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "w") as fh:
            json.dump(DEFAULT_PROFILE, fh, indent=2)
            fh.write("\n")
        print(f"wrote {dest}")
        return 0

    if args.command == "drift":
        d = hw.drift(profile)
        if args.json:
            print(json.dumps(d, indent=2))
        elif not d:
            print(f"in sync with {src}")
        else:
            print(f"drifted from {src}:")
            for k, v in d.items():
                print(f"  {k}: want {v['desired']!r}, hardware has {v['actual']!r}")
        return 1 if d else 0

    # apply
    if os.geteuid() != 0 and not args.dry_run:
        raise SystemExit("apply needs root (or use --dry-run)")

    # Read the hardware BEFORE writing to it. Everything below overwrites what
    # the machine came up with, which is correct -- and is also why nobody could
    # answer whether any given setting had survived. See hydroc/core/found.py.
    if not args.dry_run:
        rec = found.capture(hw, profile, args.reason)
        if rec["differences"]:
            print(f"found at {args.reason}, before applying:")
            for d in rec["differences"]:
                print(f"  {d['setting']}: hardware had {d['found']!r}, "
                      f"profile wants {d['intent']!r}")

    changes = hw.apply(profile, dry_run=args.dry_run)
    if args.json:
        print(json.dumps([c.__dict__ for c in changes], indent=2))
    elif not changes:
        print(f"nothing to do -- hardware already matches {src}")
    else:
        print(f"{'would apply' if args.dry_run else 'applied'} from {src}:")
        for c in changes:
            print(f"  {c}")

    # The chin bar is not an EC setting, so Hardware.apply() cannot reach it --
    # it is the light bar's own adapter. Without this it comes up dark after every power
    # cycle and nothing ever restores it.
    chin_ok = True
    if not args.dry_run:
        from hydroc.battery import dimming as batterylight
        from hydroc.lighting import rgb
        # Battery lighting owns the bar while unplugged: lighting it from the
        # profile here would undo that at every boot and resume on battery.
        ext = batterylight.on_external_power()
        over = batterylight.chin_override(profile, ext is False)
        res = rgb.apply_chinbar_profile({**profile, **over} if over else profile)
        if res.get("skipped"):
            print(f"  chin bar: skipped -- {res.get('error')}")
        elif res.get("ok"):
            print(f"  chin bar: {profile.get('chin_mode', 'static')}")
        else:
            chin_ok = False
            print(f"  chin bar: FAILED -- {res.get('error')}", file=sys.stderr)

    # Lock keys are not EC state either -- they belong to whoever reads the
    # keyboard. On a VT that is the kernel; once a compositor holds it, only
    # Hyprland's state can be verified, so any other is left to its own default
    # (lockkeys.unreadable_owner). A compositor starting later resets them,
    # which the daemon's SessionWatcher covers.
    #
    # A lock key that did not take is a warning, not a failed unit: it is a
    # desktop convenience, and a failed hydroc-apply reads as "the hardware
    # settings did not apply" when every one of them did.
    if not args.dry_run:
        from hydroc.keyboard import lockkeys
        boot = lockkeys.apply_at_boot(profile)
        if boot["skipped"]:
            print(f"  lock keys: left alone -- {boot['skipped']}")
        for r in boot["results"]:
            print(f"  {r['lock']} lock: "
                  + (f"{'on' if r['now'] else 'off'}" if r["ok"]
                     else f"warning -- {r['error']}"),
                  file=sys.stdout if r["ok"] else sys.stderr)

    return 0 if (all(c.ok for c in changes) and chin_ok) else 1


def icc_command(argv: list[str], as_json: bool) -> int:
    from hydroc.display import colorprofile as cp
    sub = argv[0] if argv else "status"

    if sub == "status":
        st = cp.status()
        if as_json:
            print(json.dumps(st, indent=2))
            return 0
        p = st["panel"]
        if not p:
            print(st["error"], file=sys.stderr)
            return 1
        print(f"  panel     {p['panel_id']}  {p['name'] or ''}  on {p['connector']}")
        s = st["stored"]
        if not s:
            print("  profile   none stored -- `sudo python3 -m hydroc.cli icc fetch`")
            return 0
        print(f"  profile   {s['path']}")
        print(f"            {s.get('description') or '(no description)'}, "
              f"ICC {s.get('version')}, {s.get('size')} bytes, {s.get('source')}")
        print(f"\n  Hyprland: {st['hyprland_rule']}")
        return 0

    p = cp.internal_panel()
    if not p:
        raise SystemExit("built-in panel not found (no eDP connector with an EDID)")

    if sub == "fetch":
        if os.geteuid() != 0:
            raise SystemExit("fetch needs root: the system serial number is "
                             "readable only by root")
        from hydroc.core import machine
        source = machine.peripherals().panel
        if source is None:
            raise SystemExit("this machine has no factory colour profile server in config/")
        print(f"asking {source.url} for the {p['panel_id']} factory profile ...")
        try:
            name, data, header = cp.fetch(p["panel_id"], cp.system_serial(),
                                          cp.ethernet_mac(), source.url)
            path = cp.store(p["panel_id"], data, source.source)
        except cp.ColorProfileError as e:
            raise SystemExit(f"fetch failed: {e}")
        by = "serial" if name.endswith(cp.system_serial() or "\0") else "MAC"
        print(f"  found by {by}: {header.get('description') or '(no description)'}, "
              f"ICC {header['version']}, {header['size']} bytes")
        print(f"  stored   {path}")
        return 0

    if sub == "apply":
        # The user's monitor config, so the user's process -- the daemon is
        # root and must never resolve $HOME (DESIGN.md 4.4).
        if os.geteuid() == 0:
            raise SystemExit("run `icc apply` as yourself, not root: it edits "
                             "your hyprmoncfg profiles")
        path = cp.stored_path(p["panel_id"])
        if not os.path.exists(path):
            raise SystemExit("no profile stored yet -- `sudo python3 -m hydroc.cli icc fetch`")
        try:
            res = cp.apply_hyprmoncfg(path, p["panel_id"])
        except (cp.ColorProfileError, OSError, ValueError) as e:
            raise SystemExit(f"apply failed: {e}")
        for n in res["profiles"]:
            print(f"  hyprmoncfg profile {n!r}: icc set")
        for n in res["unchanged"]:
            print(f"  hyprmoncfg profile {n!r}: already set")
        if not res["profiles"] and not res["unchanged"]:
            print("  no saved hyprmoncfg profile includes this panel")
        if res["live"]:
            print(f"  {res['live']}: icc set for the current layout")
            if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
                import subprocess
                r = subprocess.run(["hyprctl", "reload"], capture_output=True, text=True)
                print(f"  hyprctl reload: {(r.stdout or r.stderr).strip()}")
        print("\n  A layout that is not a saved profile is regenerated by hyprmoncfg on the\n"
              "  next display change WITHOUT the icc line. Save it as a profile\n"
              "  (`hyprmoncfg save NAME`) and run this again to make it stick.")
        return 0

    if sub == "import":
        if len(argv) < 2:
            raise SystemExit("usage: icc import FILE")
        try:
            path = cp.import_file(argv[1], p["panel_id"])
        except (cp.ColorProfileError, OSError) as e:
            raise SystemExit(f"import failed: {e}")
        print(f"stored {path}")
        return 0

    raise SystemExit(f"unknown icc command {sub!r} (status | fetch | import FILE)")


def display_command(argv: list[str], as_json: bool) -> int:
    from hydroc.display import colormodes as displaymode, daemon as displayd
    if not argv:
        st = displayd.call({"op": "status"})
    else:
        req: dict = {"op": "set", "params": {}}
        for a in argv:
            if a in displaymode.MODES:
                req["mode"] = a
            elif a == "reset":
                req["reset"] = True
            elif "=" in a and a.split("=", 1)[0] in displaymode.LIMITS:
                k, v = a.split("=", 1)
                req["params"][k] = v
            else:
                raise SystemExit(f"display: {a!r} is not a mode ({', '.join(displaymode.ORDER)}), "
                                 f"reset, or key=value ({', '.join(displaymode.LIMITS)})")
        st = displayd.call(req)
    if as_json:
        print(json.dumps(st, indent=2))
        return 0 if st.get("running", True) and st.get("ok", True) else 1
    if st.get("running") is False or (st.get("error") and "modes" not in st):
        print(st.get("error"), file=sys.stderr)
        return 1
    for m in st["modes"]:
        mark = "*" if m["id"] == st["mode"] else " "
        p = m["params"]
        print(f" {mark} {m['name']:<9} brightness {p['brightness']}%  "
              f"R {p['red']} G {p['green']} B {p['blue']}  {p['temperature']} K"
              + ("  (edited)" if m["edited"] else ""))
    print(f"\n  applied to {', '.join(st['applied_to']) or 'nothing'}")
    if st.get("error"):
        print(f"  {st['error']}", file=sys.stderr)
        return 1
    return 0


def locks_command(argv: list[str], profile_path: str | None,
                  as_json: bool) -> int:
    from hydroc.keyboard import lockkeys
    if not argv:
        st = lockkeys.state()
        profile, _ = load_profile(profile_path)
        st["defaults"] = {lock: profile.get(spec.profile_key)
                          for lock, spec in lockkeys.LOCKS.items()}
        if as_json:
            print(json.dumps(st, indent=2))
        elif not st["available"]:
            print(st["error"], file=sys.stderr)
            return 1
        else:
            for lock in lockkeys.LOCKS:
                d = st["defaults"][lock]
                print(f"  {lock:<5} {('on' if st[lock] else 'off') if st[lock] is not None else '?':<4}"
                      f"  default: {'leave alone' if d is None else ('on' if d else 'off')}")
        return 0

    if len(argv) != 2 or argv[0] not in lockkeys.LOCKS \
            or argv[1] not in ("on", "off", "default"):
        raise SystemExit("usage: locks [num|caps on|off|default]")
    lock, val = argv
    if os.geteuid() != 0:
        raise SystemExit("setting a lock needs root: it writes to the keyboard's "
                         "input device")
    key = lockkeys.LOCKS[lock].profile_key
    if val == "default":
        # Clear the default -- leave this lock to the desktop from now on.
        profile, src = load_profile(profile_path)
        profile[key] = None
        print(f"{lock} lock: no default (saved to {save_profile(profile, profile_path)})")
        return 0
    on = val == "on"
    r = lockkeys.set_lock(lock, on)
    if not r["ok"]:
        raise SystemExit(f"{lock} lock: FAILED -- {r['error']}")
    profile, _ = load_profile(profile_path)
    profile[key] = on
    dest = save_profile(profile, profile_path)
    print(f"{lock} lock: {'on' if on else 'off'}"
          f"{'' if r['changed'] else ' (already)'} -- default saved to {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
