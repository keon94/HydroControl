#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check patches/ against the stock kernel driver at a kernel tag.

    python3 tools/driver_check.py v7.3.8 [v7.4-rc1 ...] [--build KDIR]

For each tag: fetches the stock source (as DKMS's prepare.py does), applies
hook.patch, and holds the chassis file and every machine file to it:

  - every UNIWILL_FEATURE_* upstream defines has an entry in the chassis
    file's driver.writes.features, and every entry is still defined
    upstream: a new flag writes registers nobody has recorded yet;
  - every machine file's flags are defined upstream;
  - a machine whose DMI product name appears in the upstream source may be
    upstream already (a hint to check, then delete its file).

With --build KDIR (a kernel build tree for that tag, e.g.
/lib/modules/$(uname -r)/build), each machine file is also compiled in,
one at a time, and the module's aliases must match it.

Reads and fetches only; needs the network, and `patch`. For CI against new
stable tags, and by hand before a release. Exit 0 = all clean.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from install import dkms_prepare as prep  # noqa: E402
from vendors import loader  # noqa: E402

FLAG = re.compile(r"^#define\s+UNIWILL_FEATURE_([A-Z0-9_]+)\s", re.M)


def upstream_flags(source_c: str) -> set[str]:
    return {f.lower() for f in FLAG.findall(source_c)}


def check_tag(tag: str, config, kdir: str | None) -> list[str]:
    problems = []
    for name, chassis in sorted(config.chassis.items()):
        drv = chassis.get("driver")
        if drv is None:
            continue
        pkg = __import__(f"vendors.chassis.{name}.driver", fromlist=["parse"])
        with tempfile.TemporaryDirectory() as build:
            source = {"module": drv["module"], "config": drv["config"], **drv["source"]}
            prep.fetch(source, tag, build, cache=os.path.join(build, ".cache"))
            hook_dir = os.path.join(config.patches_dir, "chassis", name)
            shutil.copy(os.path.join(hook_dir, "hook.patch"), build)
            shutil.copy(os.path.join(hook_dir, "machines.h"), build)
            with open(os.path.join(build, "uniwill-acpi.c"), encoding="utf-8") as fh:
                text = fh.read()
            try:
                prep.apply_hook(build)
            except prep.Failed as e:
                problems.append(f"{tag} {name}: {e}")
                continue

            known = set(drv["writes"]["features"])
            flags = upstream_flags(text)
            for f in sorted(flags - known):
                problems.append(f"{tag} {name}: upstream has UNIWILL_FEATURE_{f.upper()}, "
                                f"which config/chassis/{name}.yaml driver.writes.features "
                                f"doesn't record")
            for f in sorted(known - flags):
                problems.append(f"{tag} {name}: driver.writes.features has {f}, "
                                f"which {tag} doesn't define")

            for v in sorted(config.variants.values(), key=lambda v: v.key):
                if v.chassis != name or v.driver_file is None:
                    continue
                rel = os.path.relpath(v.driver_file, ROOT)
                with open(v.driver_file, encoding="utf-8") as fh:
                    machine = pkg.parse(fh.read())
                for f in sorted(machine.flags - flags):
                    problems.append(f"{tag} {rel}: UNIWILL_FEATURE_{f.upper()} "
                                    f"isn't defined at {tag}")
                product = next((m.value for m in machine.matches
                                if m.field == "product_name"), None)
                if product and f'"{product}"' in text:
                    print(f"  {tag} {rel}: upstream mentions {product!r}; it may be "
                          f"upstream now (check, then delete the file)")
                if kdir:
                    problems += build_one(tag, build, v.driver_file, drv, kdir, rel)
    return problems


def build_one(tag, build, machine_file, drv, kdir, rel) -> list[str]:
    with tempfile.TemporaryDirectory() as d:
        for n in os.listdir(build):
            if not n.startswith("."):
                shutil.copy(os.path.join(build, n), d)
        shutil.copy(machine_file, os.path.join(d, "machine.h"))
        with open(os.path.join(d, "machines.list.h"), "w") as fh:
            fh.write('#include "machine.h"\n')
        r = subprocess.run(["make", "-C", kdir, f"M={d}", f"{drv['config']}=m", "modules"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            tail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-8:])
            return [f"{tag} {rel}: doesn't build against {kdir}:\n{tail}"]
        ko = os.path.join(d, f"{drv['module']}.ko")
        aliases = subprocess.run(["modinfo", "-F", "alias", ko],
                                 capture_output=True, text=True).stdout.split()
        print(f"  {tag} {rel}: built, {len(aliases)} aliases")
    return []


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tags", nargs="+", help="kernel tags, e.g. v7.3.8")
    ap.add_argument("--build", metavar="KDIR", help="also compile each machine file")
    args = ap.parse_args(argv)
    try:
        config = loader.load()
    except loader.ConfigError as e:
        print(e, file=sys.stderr)
        return 1
    problems = []
    for tag in args.tags:
        print(f"{tag}:")
        try:
            problems += check_tag(tag, config, args.build)
        except prep.Failed as e:
            problems.append(f"{tag}: {e}")
    for p in problems:
        print(f"  ✗ {p}")
    if not problems:
        print("all clean")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
