# SPDX-License-Identifier: MIT
"""
hydroc.cli.profile — the saved profile as a JSON file: written out for a
backup or to edit, and taken back in. It is kept in the machine's store,
which isn't a file to copy or edit by hand.
"""

from __future__ import annotations

import json
from typing import Annotated

import typer

from hydroc.cli.options import ProfilePath
from hydroc.cli.output import fail
from hydroc.core import profile_store
from hydroc.storage import files
from hydroc.storage.base import StoreError
from hydroc.storage.jsonfile import JsonFileSection

app = typer.Typer(help="The saved profile as a JSON file: export it, import it.",
                  no_args_is_help=True)

File = Annotated[str, typer.Argument(help="The JSON file.")]


@app.command("export")
def export(file: Annotated[str, typer.Argument(
               help="The JSON file to write; - for standard output.")] = "-",
           profile_path: ProfilePath = None) -> None:
    """Write the saved profile out as JSON."""
    profile, src = profile_store.open_profile_store(profile_path).load()
    if file == "-":
        typer.echo(json.dumps(profile, indent=2))
        return
    try:
        files.write_json(file, profile)
    except OSError as e:
        fail(f"couldn't write {file}: {e}")
    typer.echo(f"wrote {file} from {src}")


@app.command("import")
def import_(file: File, profile_path: ProfilePath = None) -> None:
    """Keep a JSON file as the saved profile, in place of the one kept.

    Needs root for the machine's store. Put it in force with hydroc apply,
    or by restarting hydroc-server."""
    try:
        profile = JsonFileSection(file).read()
    except StoreError as e:
        fail(str(e))
    if not profile:
        fail(f"{file}: no profile there")
    profile, _ = profile_store.migrate_profile(profile)
    kept = profile_store.open_profile_store(profile_path)
    try:
        kept.save(profile)
    except OSError as e:
        fail(f"couldn't keep it in {kept.where}: {e}")
    typer.echo(f"kept {file} in {kept.where}")
