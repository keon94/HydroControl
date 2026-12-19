#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""
tools/compat_probe.py — is this laptop close enough to a HYDROC-16 to be worth trying?

The installer refuses to run on anything but an Eluktronics HYDROC-16, and it
should: EC register layouts differ between chassis, and the same address that
sets a power limit here could mean something else entirely on another board.
That guard is not decoration.

But "refuses to install" is not the same as "cannot work". Other Uniwill/Tongfang
machines share the EC and the ACPI accessors, and the driver's own DMI table
already covers TUXEDO, Schenker, Machenike and AiStone boards. This gathers the
evidence needed to decide, and gathers it *safely*.

WHAT THIS DOES NOT DO
---------------------
It never writes. Not one byte, to any register, ever. It also skips the fan
tachometer registers, which are the one read known to stall this EC's fan
control loop (vendors/chassis/uniwill/README.md, EC pacing). Reads are paced at the interval the driver uses.

USAGE
-----
On a KNOWN-GOOD HYDROC-16, make a reference:

    sudo python3 tools/compat_probe.py --save hydroc16.json

On the candidate machine, compare against it:

    sudo python3 tools/compat_probe.py --compare hydroc16.json

Needs only `acpi_call` — not the uniwill-laptop module, and not an install:

    sudo modprobe acpi_call
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))  # the repository root

from engine.gpu import mode as gpumode         # noqa: E402
from engine.core import machine  # noqa: E402
from vendors.chassis.uniwill.ec import ECUnavailable, Transport as EC  # noqa: E402
from engine.core.hardware import Hardware           # noqa: E402
from vendors.chassis.uniwill.driver import HWMON_NAME, PLATFORM  # noqa: E402

# Identity and capability registers only. No tachos (0x0464/5, 0x046C/D) and
# nothing in a range we have not already characterised.
IDENTITY = {
    0x0740: "PROJECT_ID",
    0x078E: "FAN_CTRL caps (b3 charge profiles, b6 HAS_UW_FAN_CTRL)",
    0x0742: "SUPPORT_5",
    0x0765: "SUPPORT_1",
    0x0766: "SUPPORT_2",
}

LAYOUT = {
    0x0727: "custom-profile latch (b6) / double-PL4 (b7)",
    0x0751: "MANUAL_FAN_CTRL",
    0x075B: "PWM_1",
    0x075C: "PWM_2",
    0x0768: "SWITCH_STATUS",
    0x0783: "PL1_SETTING",
    0x0784: "PL2_SETTING",
    0x0785: "PL4_SETTING",
    0x07A5: "OEM_3",
    0x07A6: "OEM_4 (charging profile b5:4)",
    0x046A: "PL1_LIVE",
    0x046B: "PL2_LIVE",
    0x046E: "PL3_LIVE",
    0x046F: "PL4_LIVE",
}

# What the next G2 decisions need, read and never written. Each is named for
# the decision it feeds (config/ has the G2 write its mode register and
# nothing else until then). 0x0786 is here to learn what the G2 keeps there -- a fan PWM default
# per the vendor's Windows tool -- not to treat it as a TCC offset.
G2_OPEN = {
    0x072A: "GPU_STATUS mux mirror (G2: 0 hybrid, 1 dGPU, 2 iGPU)",
    0x0741: "AP_OEM (b0 manual control -- the driver sets it on bind)",
    0x0726: "b7 power mgmt, b3 AC auto-boot",
    0x0743: "cTGP/DB control (b0 general, b1 DB, b2 cTGP)",
    0x0744: "cTGP offset   (driver probe writes 0)",
    0x0745: "TPP offset    (driver probe writes 255)",
    0x0746: "DB offset     (driver probe writes 25)",
    0x074E: "b4 Fn lock",
    0x0786: "G1 TCC offset / G2 fan PWM default -- READ ONLY",
    0x07AB: "performance mode index",
    0x07C5: "UNIVERSAL_FAN_CTRL (b7 split tables)",
    0x07C6: "AP_OEM_6 (b2 universal fan enable)",
    0x07C7: "b1 LPP cooler link",
}

ROMID_RANGE = range(0x0770, 0x077E)


def dmi() -> dict:
    out = {}
    for key, f in (("vendor", "sys_vendor"), ("board", "board_name"),
                   ("product", "product_name"), ("sku", "product_sku"),
                   ("bios", "bios_version")):
        try:
            with open(f"/sys/class/dmi/id/{f}") as fh:
                out[key] = fh.read().strip()
        except OSError:
            out[key] = None
    return out


def usb_ids() -> list[str]:
    try:
        r = subprocess.run(["lsusb"], capture_output=True, text=True, timeout=10)
        return sorted({l.split()[5] for l in r.stdout.splitlines()
                       if len(l.split()) > 5 and l.split()[5].startswith("048d:")})
    except Exception:
        return []


def collect() -> dict:
    info: dict = {"dmi": dmi(), "kernel": os.uname().release,
                  "usb_048d": usb_ids()}

    ok, why = EC.available()
    if not ok:
        info["ec"] = {"reachable": False, "error": why}
        return info

    ec = EC()
    try:
        probe = ec.read(0x0740)
    except ECUnavailable as e:
        # No \_SB.INOU.ECRR in this DSDT, most likely. That is the single most
        # important compatibility fact there is.
        info["ec"] = {"reachable": False,
                      "error": f"ACPI accessor did not answer: {e}"}
        return info

    regs: dict = {}
    for addr in list(IDENTITY) + list(LAYOUT) + list(G2_OPEN):
        try:
            regs[f"0x{addr:04X}"] = ec.read(addr)
        except ECUnavailable:
            regs[f"0x{addr:04X}"] = None

    rom = ""
    try:
        rom = "".join(chr(ec.read(a)) for a in ROMID_RANGE)
        rom = "".join(c if 32 <= ord(c) < 127 else "." for c in rom).strip()
    except ECUnavailable:
        rom = "?"

    info["ec"] = {"reachable": True, "project_id": probe, "rom_id": rom,
                  "registers": regs}

    # The first match of a sorted glob, as the driver adapter resolves it.
    info["uniwill_hwmon"] = next(
        (d for d in sorted(glob.glob("/sys/class/hwmon/hwmon*"))
         if _name(d) == HWMON_NAME), None)
    # The driver symlink, not the directory: INOU0000:00 is created by ACPI
    # enumeration whether or not anything binds it, so the directory said
    # "bound" on a machine with no driver loaded. And which driver, since
    # tuxedo-drivers can claim the same device.
    info["driver_bound"] = Hardware.driver_bound()
    try:
        info["driver"] = os.path.basename(
            os.readlink(os.path.join("/", PLATFORM, "driver")))
    except OSError:
        info["driver"] = None
    info["model"] = machine.summary()
    info["gpu_mode"] = _gpu_mode()
    return info



def _name(hwmon: str) -> str | None:
    try:
        with open(os.path.join(hwmon, "name")) as fh:
            return fh.read().strip()
    except OSError:
        return None

def _gpu_mode() -> dict:
    """The firmware GPU mode as the package reads it, for this model."""
    try:
        st = gpumode.status()
    except Exception as e:                       # noqa: BLE001
        return {"error": str(e)}
    return {k: st.get(k) for k in ("supported", "mode", "error",
                                   "igpu_present", "dgpu_present")}


def describe(info: dict) -> None:
    d = info["dmi"]
    print(f"  vendor : {d['vendor']}")
    print(f"  board  : {d['board']}")
    print(f"  product: {d['product']}   sku: {d['sku']}")
    print(f"  bios   : {d['bios']}")
    print(f"  kernel : {info['kernel']}")
    print(f"  USB 048d devices: {', '.join(info['usb_048d']) or 'none'}")
    print(f"  uniwill hwmon   : {info.get('uniwill_hwmon') or 'not present'}")
    print(f"  INOU0000:00 bound: {info.get('driver_bound')}"
          f"{' (' + info['driver'] + ')' if info.get('driver') else ''}")
    m = info.get("model")
    if m:
        print(f"  model  : {m['name'] or 'unidentified'} -- {m['why']}"
              f"{'; ' + m['error'] if m.get('error') else ''}")
    g = info.get("gpu_mode")
    if g and g.get("supported"):
        print(f"  GPU mode: {g.get('mode') or g.get('error')}")

    ec = info["ec"]
    if not ec["reachable"]:
        print(f"\n  EC: NOT REACHABLE -- {ec['error']}")
        return
    print(f"\n  EC reachable. PROJECT_ID = 0x{ec['project_id']:02X}"
          f"   ROM ID = {ec['rom_id']!r}")
    for addr, label in (list(IDENTITY.items()) + list(LAYOUT.items())
                        + list(G2_OPEN.items())):
        v = ec["registers"].get(f"0x{addr:04X}")
        shown = "unreadable" if v is None else f"0x{v:02X}  {format(v, '08b')}"
        print(f"    0x{addr:04X}  {shown:<22} {label}")


def compare(ref: dict, cur: dict) -> None:
    print("\n=== comparison with the reference ===")
    r, c = ref.get("ec", {}), cur.get("ec", {})
    if not r.get("reachable") or not c.get("reachable"):
        print("  One side has no EC access; nothing to compare.")
        return

    same_project = r["project_id"] == c["project_id"]
    print(f"  PROJECT_ID   reference 0x{r['project_id']:02X}   "
          f"this 0x{c['project_id']:02X}   "
          f"{'MATCH' if same_project else 'DIFFERENT'}")
    print(f"  ROM ID       reference {r['rom_id']!r}   this {c['rom_id']!r}")

    caps_same = True
    print("\n  capability registers:")
    for addr in IDENTITY:
        k = f"0x{addr:04X}"
        a, b = r["registers"].get(k), c["registers"].get(k)
        same = a == b
        caps_same &= same
        print(f"    {k}  ref 0x{a:02X}  this 0x{b:02X}  "
              f"{'same' if same else 'DIFFERS'}" if a is not None and b is not None
              else f"    {k}  unreadable on one side")

    print("\n  layout registers (values will differ; presence is the point):")
    unreadable = []
    for addr in LAYOUT:
        k = f"0x{addr:04X}"
        if c["registers"].get(k) is None:
            unreadable.append(k)
    print(f"    unreadable here: {', '.join(unreadable) if unreadable else 'none'}")

    print("\n=== verdict ===")
    if same_project and caps_same:
        print("  Same PROJECT_ID and identical capability bytes. This is very")
        print("  likely the same EC layout. Worth adding the board to the DMI")
        print("  allowlist and testing carefully, starting with read-only.")
    elif same_project:
        print("  Same PROJECT_ID but the capability bytes differ, so the feature")
        print("  set is not identical. Related, not the same. Do not assume any")
        print("  register means what it means on the HYDROC-16.")
    else:
        print("  Different PROJECT_ID. Treat every register as unknown. The")
        print("  ACPI accessors may still work, but the map does not carry over.")
    print("\n  Nothing here justifies bypassing the installer's DMI guard on its")
    print("  own. It tells you whether investigating further is worthwhile.")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--save", metavar="FILE", help="write this machine as a reference")
    ap.add_argument("--compare", metavar="FILE", help="compare against a reference")
    args = ap.parse_args()

    if os.geteuid() != 0:
        print("needs root to read the EC: sudo python3 tools/compat_probe.py")
        return 1

    print("=== this machine ===")
    info = collect()
    describe(info)

    if args.save:
        try:
            with open(args.save, "w") as fh:
                json.dump(info, fh, indent=2)
            print(f"\nwrote {args.save}")
        except OSError as e:
            print(f"\ncould not write {args.save}: {e}")

    if args.compare:
        try:
            with open(args.compare) as fh:
                ref = json.load(fh)
        except (OSError, ValueError) as e:
            print(f"\ncould not read {args.compare}: {e}")
            return 1
        compare(ref, info)
    return 0


if __name__ == "__main__":
    sys.exit(main())
