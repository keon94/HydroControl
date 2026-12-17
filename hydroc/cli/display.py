# SPDX-License-Identifier: MIT
"""
hydroc.cli.display — the display's colour modes, through the user's
display daemon (hydroc.display.daemon): which is in force, picking one,
and adjusting or resetting it.
"""

from __future__ import annotations

import json
from typing import Annotated

import typer

from hydroc.cli.options import AsJson
from hydroc.cli.output import exit_with, fail, warn

SETTINGS = Annotated[list[str] | None, typer.Argument(
    help="A mode, `reset`, and key=value pairs (brightness, red, green, blue, "
         "temperature). None: list the modes.", show_default=False)]


def display(settings: SETTINGS = None, as_json: AsJson = False) -> None:
    """The display's colour modes.

    Lists them, or picks one and adjusts it:
    `display custom temperature=5000 blue=110`, `display custom reset`."""
    from hydroc.display import daemon as displayd
    st = displayd.call(_request(settings) if settings else {"op": "status"})
    if as_json:
        typer.echo(json.dumps(st, indent=2))
        exit_with(0 if st.get("running", True) and st.get("ok", True) else 1)
        return
    if st.get("running") is False or (st.get("error") and "modes" not in st):
        fail(st.get("error"))
    for m in st["modes"]:
        mark = "*" if m["id"] == st["mode"] else " "
        p = m["params"]
        typer.echo(f" {mark} {m['name']:<9} brightness {p['brightness']}%  "
                   f"R {p['red']} G {p['green']} B {p['blue']}  {p['temperature']} K"
                   + ("  (edited)" if m["edited"] else ""))
    typer.echo(f"\n  applied to {', '.join(st['applied_to']) or 'nothing'}")
    if st.get("error"):
        warn(f"  {st['error']}")
        exit_with(1)


def _request(settings: list[str]) -> dict:
    """The daemon's `set` request from the words given."""
    from hydroc.display import colormodes
    req: dict = {"op": "set", "params": {}}
    for a in settings:
        key = a.split("=", 1)[0]
        if a in colormodes.MODES:
            req["mode"] = a
        elif a == "reset":
            req["reset"] = True
        elif "=" in a and key in colormodes.LIMITS:
            req["params"][key] = a.split("=", 1)[1]
        else:
            fail(f"display: {a!r} is not a mode ({', '.join(colormodes.ORDER)}), "
                 f"reset, or key=value ({', '.join(colormodes.LIMITS)})")
    return req
