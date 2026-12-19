# SPDX-License-Identifier: MIT
"""
engine.cli.options — the options several commands take, declared once.
"""

from __future__ import annotations

from typing import Annotated

import typer

AsJson = Annotated[bool, typer.Option("--json", help="Print JSON instead of text.")]
ProfilePath = Annotated[str | None, typer.Option(
    "--profile", "-p", help="The profile JSON to use instead of the saved one.")]
