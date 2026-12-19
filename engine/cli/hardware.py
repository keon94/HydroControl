# SPDX-License-Identifier: MIT
"""
engine.cli.hardware — the machine's state: what's available, what it's
set to, its live readings, how it differs from the saved profile, and
putting the profile in force.
"""

from __future__ import annotations

import json
import os
from typing import Annotated

import typer

from engine.cli.options import AsJson, ProfilePath
from engine.cli.output import exit_with, fail, show, warn
from engine.core import machine, profile_store
from engine.core.hardware import Hardware


def status(as_json: AsJson = False) -> None:
    """What this machine offers.

    The driver, the EC, the machine's features."""
    st = Hardware().status()
    show(st, as_json=as_json)
    if not st["driver_loaded"]:
        warn("\n  The platform driver is not bound. Fans, temps, battery\n"
             "  modes and toggles are all unavailable until it loads.")
    if not st["ec_available"]:
        warn(f"\n  Nothing will be written: {st['ec_error']}")


def state(as_json: AsJson = False) -> None:
    """The hardware's state as read now."""
    show(Hardware().read_state(), as_json=as_json)


def telemetry(as_json: AsJson = False) -> None:
    """Live readings.

    Temperatures, fans, power, the battery."""
    show(Hardware().telemetry(), as_json=as_json)


def drift(profile_path: ProfilePath = None, as_json: AsJson = False) -> None:
    """The hardware vs the saved profile.

    Exit status 1 if they differ."""
    profile, src = profile_store.open_profile_store(profile_path).load()
    d = Hardware().drift(profile)
    if as_json:
        typer.echo(json.dumps(d, indent=2))
    elif not d:
        typer.echo(f"in sync with {src}")
    else:
        typer.echo(f"drifted from {src}:")
        for k, v in d.items():
            typer.echo(f"  {k}: want {v['desired']!r}, hardware has {v['actual']!r}")
    exit_with(1 if d else 0)


def write_default_profile(profile_path: ProfilePath = None) -> None:
    """Write the built-in default profile."""
    kept = profile_store.open_profile_store(profile_path).save(profile_store.DEFAULT_PROFILE)
    typer.echo(f"wrote {kept}")


def apply(profile_path: ProfilePath = None, as_json: AsJson = False,
          dry_run: Annotated[bool, typer.Option(
              "--dry-run", help="Say what would change; write nothing.")] = False,
          reason: Annotated[str, typer.Option(
              help="What triggered this apply (boot, resume, ...), recorded with "
                   "the pre-apply hardware capture.")] = "apply") -> None:
    """Put the saved profile in force.

    Needs root, unless --dry-run."""
    if os.geteuid() != 0 and not dry_run:
        fail("apply needs root (or use --dry-run)")
    if not dry_run:
        _check_gate()
    from engine.apply import apply_saved
    profile, src = profile_store.open_profile_store(profile_path).load()
    r = apply_saved(Hardware(), profile, src, reason, dry_run=dry_run)
    if as_json:
        typer.echo(json.dumps([c.__dict__ for c in r.changes], indent=2))
    else:
        for line in r.lines:
            typer.echo(line)
    for line in r.warnings:
        warn(line)
    exit_with(0 if r.ok else 1)


def _check_gate() -> None:
    """The service's gate, asked here too: a write from the command line
    waits for the same answer the app asks for."""
    from engine.core.gate import FirmwareGate
    gate = FirmwareGate(machine.current)
    gate.start(lambda: None)
    if gate.held:
        fail(f"apply is held: {gate.status()['why']}\n"
             "Answer it in the app (Ignore or Ignore Once) first.")
