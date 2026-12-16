#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""DKMS's PRE_BUILD for the driver package: fetch the stock driver source for
the kernel being built, and apply HydroControl's hook to it.

    prepare.py <kernelver>          (DKMS runs it in the package's build dir)

The installer copies this file into /usr/src/<module>-<version>/ as
prepare.py, beside `source.json` (the chassis file's driver.source, and the
module's CONFIG_ name), `hook.patch`, `machines.h`, `machines.list.h` and the
variant's machine file (docs/declarative-vendors.md, "The kernel driver").
Standard library only: it runs from DKMS, at kernel-install time, on its own.

The source is fetched at the tag of the kernel being built, never a pinned
ref: the driver uses kernel-internal APIs. Each fetch is kept in CACHE, so a
rebuild for a kernel already fetched for works offline. A kernel never
fetched for needs the network; without it this fails, DKMS skips the
module, the stock one loads, and `make repair` builds it later.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

CACHE = "/var/cache/hydrocontrol/driver-source"
TIMEOUT_S = 30
# git.kernel.org refuses urllib's default agent (HTTP 403).
USER_AGENT = "HydroControl-driver-fetch/1"


class Failed(Exception):
    pass


def kernel_tag(kernelver: str) -> str:
    """The upstream tag a kernel release is built from.

        7.3.8-300.fc45.x86_64  -> v7.3.8
        7.3.0-1.fc45.x86_64    -> v7.3      (an x.y.0 is tagged vX.Y)
        7.4.0-0.rc3.fc46       -> v7.4-rc3
        6.12.4-arch1-1         -> v6.12.4
    """
    m = re.match(r"^(\d+)\.(\d+)(?:\.(\d+))?(.*)$", kernelver)
    if not m:
        raise Failed(f"can't tell which upstream release kernel {kernelver!r} is")
    major, minor, patch, rest = m.group(1), m.group(2), int(m.group(3) or 0), m.group(4)
    if patch:
        return f"v{major}.{minor}.{patch}"
    rc = re.search(r"(?:^|[.\-_])rc(\d+)", rest)
    return f"v{major}.{minor}" + (f"-rc{rc.group(1)}" if rc else "")


def url(source: dict, tag: str, name: str) -> str:
    """A file at a tag, from a cgit repository's plain/ view."""
    return f"{source['git'].rstrip('/')}/plain/{source['path'].strip('/')}/{name}?h={tag}"


def fetch(source: dict, tag: str, dest: str, cache: str = CACHE) -> str:
    """Every source file into `dest`: from the network, else from the cache.
    Returns where they came from."""
    kept = os.path.join(cache, tag)
    try:
        got = {}
        for name in source["files"]:
            req = urllib.request.Request(url(source, tag, name),
                                         headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
                body = r.read()
            # cgit answers an unknown ref with an empty 200, not a 404.
            if not body:
                raise Failed(f"{url(source, tag, name)} is empty: no {tag} there?")
            got[name] = body
    except (OSError, urllib.error.URLError) as e:
        if all(os.path.isfile(os.path.join(kept, n)) for n in source["files"]):
            for n in source["files"]:
                shutil.copyfile(os.path.join(kept, n), os.path.join(dest, n))
            return f"the cache ({kept}; the fetch failed: {e})"
        if isinstance(e, urllib.error.HTTPError):
            raise Failed(f"can't fetch the driver source for {tag}: "
                         f"{e.url} answered {e}") from None
        raise Failed(f"can't fetch the driver source for {tag}: {e}\n"
                     f"  Connect to the network, then run `make repair`.") from None
    for name, body in got.items():
        with open(os.path.join(dest, name), "wb") as fh:
            fh.write(body)
    try:
        os.makedirs(kept, exist_ok=True)
        for name, body in got.items():
            with open(os.path.join(kept, name), "wb") as fh:
                fh.write(body)
    except OSError:
        pass                                    # a cache, not a requirement
    return url(source, tag, "")


def apply_hook(build: str) -> None:
    r = subprocess.run(["patch", "-p1", "--forward", "--fuzz=0", "--batch",
                        "-i", "hook.patch"], cwd=build, capture_output=True, text=True)
    if r.returncode != 0:
        raise Failed("hook.patch doesn't apply to this kernel's driver; upstream "
                     "moved the lines it anchors on:\n" + (r.stdout + r.stderr).strip())


def prepare(kernelver: str, build: str = ".", cache: str = CACHE) -> str:
    with open(os.path.join(build, "source.json"), encoding="utf-8") as fh:
        source = json.load(fh)
    tag = kernel_tag(kernelver)
    where = fetch(source, tag, build, cache)
    apply_hook(build)
    return f"{source['module']} {tag} from {where}, hook applied"


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: prepare.py <kernelver>", file=sys.stderr)
        return 64
    try:
        print(prepare(argv[0]))
    except Failed as e:
        print(f"prepare.py: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
