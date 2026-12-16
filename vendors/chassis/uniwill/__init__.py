# SPDX-License-Identifier: MIT
"""The Uniwill chassis: its EC transport (ec.py), and the two things the
loader asks every chassis package for.

    check(variant, where)   rules on the Uniwill sections that the schema
                            can't express
    read_match(chassis)     what this machine's EC says for match.chassis,
                            or None when the EC can't be read
"""

from __future__ import annotations

from typing import Mapping


def check(variant: Mapping, where: str) -> list[str]:
    """A variant's Uniwill sections, past the schema.

    - One GPU mode per byte: a byte that read as two modes couldn't be
      shown, and writing either would be a guess.
    - Fan curves are named for modes the variant has.
    - The GPU power's min_w is at most its max_w.
    """
    problems = []
    owner: dict[int, str] = {}
    for name, m in variant.get("gpu_mode", {}).get("modes", {}).items():
        if m["value"] in owner:
            problems.append(f"{where}/gpu_mode/modes/{name}: 0x{m['value']:02X} "
                            f"is already {owner[m['value']]}")
        owner.setdefault(m["value"], name)
    modes = variant.get("modes", {})
    for name in variant.get("defaults", {}).get("fan_curves", {}):
        if name not in modes:
            problems.append(f"{where}/defaults/fan_curves/{name}: not one of modes")
    gp = variant.get("gpu_power")
    if gp and gp["min_w"] > gp["max_w"]:
        problems.append(f"{where}/gpu_power: min_w {gp['min_w']} is above max_w {gp['max_w']}")
    return problems


def read_match(chassis: Mapping) -> dict | None:
    """{"project_id": byte} from the EC, or None if it can't be read (not
    root, or acpi_call not loaded). Reads one byte; writes nothing."""
    from .ec import ECUnavailable, Transport
    ok, _why = Transport.available(chassis["ec"]["acpi_call"])
    if not ok:
        return None
    try:
        pid = Transport.from_chassis(chassis).read(chassis["identity"]["project_id"])
    except ECUnavailable:
        return None
    return {"project_id": pid}
