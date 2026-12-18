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
    - The fan tables' latch is a register field the variant has, and its
      mode tables are named for modes it has, one table per fan.
    """
    from vendors.loader import field_problems
    problems = []
    owner: dict[int, str] = {}
    for name, m in variant.get("gpu_mode", {}).get("modes", {}).items():
        if m["value"] in owner:
            problems.append(f"{where}/gpu_mode/modes/{name}: 0x{m['value']:02X} "
                            f"is already {owner[m['value']]}")
        owner.setdefault(m["value"], name)
    fc = variant.get("fan_curve")
    if fc is None:
        return problems
    at = f"{where}/fan_curve"
    if "latch" in fc:
        problems += field_problems(variant.get("registers", {}), fc["latch"], f"{at}/latch")
    modes = variant.get("modes", {})
    for name, tables in fc.get("mode_tables", {}).items():
        if name not in modes:
            problems.append(f"{at}/mode_tables/{name}: not one of modes")
        if set(tables) != set(fc["fans"]):
            problems.append(f"{at}/mode_tables/{name}: has {sorted(tables)}, "
                            f"the fans are {sorted(fc['fans'])}")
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
