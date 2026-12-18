# SPDX-License-Identifier: MIT
"""
hydroc.cli.app — the command line's root: its commands, by name, each from
the module of its concept.
"""

from __future__ import annotations

import typer

from hydroc.cli import display, doctor, hardware, icc, locks, profile

COMMANDS = {
    "status": hardware.status,
    "state": hardware.state,
    "telemetry": hardware.telemetry,
    "drift": hardware.drift,
    "apply": hardware.apply,
    "write-default-profile": hardware.write_default_profile,
    "doctor": doctor.doctor,
    "locks": locks.locks,
    "display": display.display,
}
GROUPS = {"icc": icc.app, "profile": profile.app}


def build() -> typer.Typer:
    """The root app: plain help text (no rich markup), no shell-completion
    options (it runs as root), and tracebacks without their locals."""
    app = typer.Typer(name="hydroc", help="HydroControl: inspect and apply the machine's state.",
                      rich_markup_mode=None, add_completion=False,
                      pretty_exceptions_show_locals=False, no_args_is_help=True)
    for name, command in COMMANDS.items():
        app.command(name)(command)
    for name, group in GROUPS.items():
        app.add_typer(group, name=name)
    return app


def main(argv: list[str] | None = None) -> None:
    """Run the command line; exits with the command's status."""
    build()(args=argv, prog_name="hydroc")
