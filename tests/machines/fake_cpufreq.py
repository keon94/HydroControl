# SPDX-License-Identifier: MIT
"""A stand-in for the kernel's cpufreq policies, under a temporary root.
Like the kernel, a write is clamped to the policy's own hardware range; the
clamping happens when the file is read back."""

import os

POLICIES = "sys/devices/system/cpu/cpufreq"


def make_policies(root: str, ranges: list[tuple[int, int]]) -> None:
    """One policy per (cpuinfo_min, cpuinfo_max) in kHz, each held to its
    whole range."""
    for n, (lo, hi) in enumerate(ranges):
        d = os.path.join(root, POLICIES, f"policy{n}")
        os.makedirs(d, exist_ok=True)
        for name, v in (("cpuinfo_min_freq", lo), ("cpuinfo_max_freq", hi),
                        ("scaling_min_freq", lo), ("scaling_max_freq", hi)):
            with open(os.path.join(d, name), "w") as fh:
                fh.write(f"{v}\n")


def clamp(root: str) -> None:
    """Hold each policy's scaling files to its cpuinfo range, as the kernel
    does on a write."""
    base = os.path.join(root, POLICIES)
    for p in os.listdir(base):
        lo, hi, smin, smax = read_policy(root, int(p.removeprefix("policy")), raw=True)
        smax = max(lo, min(hi, smax))
        smin = max(lo, min(smax, smin))
        for name, v in (("scaling_min_freq", smin), ("scaling_max_freq", smax)):
            with open(os.path.join(base, p, name), "w") as fh:
                fh.write(f"{v}\n")


def read_policy(root: str, n: int, raw: bool = False) -> tuple[int, int, int, int]:
    """(cpuinfo_min, cpuinfo_max, scaling_min, scaling_max) of policy `n`,
    in kHz, clamped as the kernel would have them unless `raw`."""
    if not raw:
        clamp(root)
    d = os.path.join(root, POLICIES, f"policy{n}")
    out = []
    for f in ("cpuinfo_min_freq", "cpuinfo_max_freq", "scaling_min_freq", "scaling_max_freq"):
        with open(os.path.join(d, f)) as fh:
            out.append(int(fh.read()))
    return tuple(out)
