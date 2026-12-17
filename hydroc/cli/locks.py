# SPDX-License-Identifier: MIT
"""
hydroc.cli.locks — Num Lock and Caps Lock on the built-in keyboard: their
state and the default each is put to, and setting one.
"""

from __future__ import annotations

import json
import os
from enum import StrEnum
from typing import Annotated

import typer

from hydroc.cli.options import AsJson, ProfilePath
from hydroc.cli.output import fail
from hydroc.core import profile_store
from hydroc.keyboard import lockkeys

Lock = StrEnum("Lock", {name: name for name in lockkeys.LOCKS})    # num, caps


class Setting(StrEnum):
    on = "on"
    off = "off"
    default = "default"          # no default: left to the desktop


def locks(lock: Annotated[Lock | None, typer.Argument(show_default=False)] = None,
          setting: Annotated[Setting | None, typer.Argument(show_default=False)] = None,
          profile_path: ProfilePath = None, as_json: AsJson = False) -> None:
    """Num Lock and Caps Lock.

    Each lock's state and default; or set one (root): `locks num on`,
    `locks caps default` to leave it to the desktop."""
    if lock is None:
        _show(profile_path, as_json)
    elif setting is None:
        fail("usage: locks [num|caps on|off|default]")
    else:
        _set(lock.value, setting, profile_path)


def _show(profile_path: str | None, as_json: bool) -> None:
    st = lockkeys.state()
    profile, _ = profile_store.load_profile(profile_path)
    st["defaults"] = {lock: profile.get(spec.profile_key)
                      for lock, spec in lockkeys.LOCKS.items()}
    if as_json:
        typer.echo(json.dumps(st, indent=2))
        return
    if not st["available"]:
        fail(st["error"])
    for lock in lockkeys.LOCKS:
        d = st["defaults"][lock]
        now = ("on" if st[lock] else "off") if st[lock] is not None else "?"
        typer.echo(f"  {lock:<5} {now:<4}"
                   f"  default: {'leave alone' if d is None else ('on' if d else 'off')}")


def _set(lock: str, setting: Setting, profile_path: str | None) -> None:
    """Set `lock` now and save it as its default; `default` clears that."""
    if os.geteuid() != 0:
        fail("setting a lock needs root: it writes to the keyboard's input device")
    key = lockkeys.LOCKS[lock].profile_key
    profile, _ = profile_store.load_profile(profile_path)
    if setting is Setting.default:
        profile[key] = None
        typer.echo(f"{lock} lock: no default (saved to "
                   f"{profile_store.save_profile(profile, profile_path)})")
        return
    on = setting is Setting.on
    r = lockkeys.set_lock(lock, on)
    if not r["ok"]:
        fail(f"{lock} lock: FAILED -- {r['error']}")
    profile[key] = on
    dest = profile_store.save_profile(profile, profile_path)
    typer.echo(f"{lock} lock: {'on' if on else 'off'}"
               f"{'' if r['changed'] else ' (already)'} -- default saved to {dest}")
