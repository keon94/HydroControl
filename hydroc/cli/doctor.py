# SPDX-License-Identifier: MIT
"""
hydroc.cli.doctor — every prerequisite, checked, with what to do about
each (hydroc.support.health), printed for a person.
"""

from __future__ import annotations

import typer

from hydroc.cli.output import exit_with
from hydroc.core.hardware import Hardware
from hydroc.support.health import diagnose


def doctor() -> None:
    """Check every prerequisite, with fixes.

    Says what to do about each that failed; exit status 1 if any did."""
    # The first line names the code that produced the rest, so a pasted
    # report is self-identifying.
    from hydroc.core.version import build_id
    typer.echo(f"  HydroControl {build_id()}\n")
    checks = diagnose(Hardware())
    bad, skipped = _print_checks(checks)
    typer.echo()
    if skipped:
        typer.echo(f"  {skipped} check(s) skipped -- they need root. "
                   "Re-run with sudo for the full picture.")
    if bad == 0:
        typer.echo("  All checks passed. Open HydroControl from the application menu,")
        typer.echo("  or run:  hydrocontrol")
    else:
        typer.echo(f"  {bad} check(s) failed -- see the note beside each.")
        if any(c.get("repair") for c in checks if not c["ok"]):
            typer.echo("  Most of these are fixed by:  make repair   (in the HydroControl folder)")
    exit_with(0 if bad == 0 else 1)


def _print_checks(checks: list[dict]) -> tuple[int, int]:
    """A line per check, its remedy under it. Returns (failed, skipped)."""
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
        typer.echo(f"  [{mark}] {c['name']:<{width}}  {detail}")
        if c.get("remedy"):
            typer.echo(f"         {c['remedy']}")
    return bad, skipped
