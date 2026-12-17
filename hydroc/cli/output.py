# SPDX-License-Identifier: MIT
"""
hydroc.cli.output — how the commands print: aligned key/value text or
JSON, and a failure on stderr with its exit status.
"""

from __future__ import annotations

import json
from typing import NoReturn

import typer


def fmt(d: dict) -> str:
    """`d` as aligned `key  value` lines."""
    width = max((len(k) for k in d), default=0)
    return "\n".join(f"  {k:<{width}}  {v}" for k, v in d.items())


def show(d, *, as_json: bool) -> None:
    """`d` as JSON, or (a dict) as aligned lines."""
    typer.echo(json.dumps(d, indent=2) if as_json else fmt(d))


def warn(message: str) -> None:
    typer.echo(message, err=True)


def fail(message: str, code: int = 1) -> NoReturn:
    """Say why on stderr and exit with `code`."""
    typer.echo(message, err=True)
    raise typer.Exit(code)


def exit_with(code: int) -> None:
    """End the command with `code`; 0 simply returns."""
    if code:
        raise typer.Exit(code)
