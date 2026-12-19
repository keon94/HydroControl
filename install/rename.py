# SPDX-License-Identifier: MIT
"""
install.rename -- an install made under the project's former name, moved
to the current one before the new one goes in.

That install ran `hydroc-server` from /opt/hydrocontrol and kept its data
under `hydroc` paths. Its unit is stopped and removed first, so nothing
writes the data while it moves; the data then moves to the paths the
service reads now (the machine's store keeps its contents under its new
file name), and the launchers, menu entries and icon it put in are removed,
since the install puts in their successors. A path whose new place is
already taken is left where it is, with a warning: nothing is overwritten.

One-off: once no install under the former name is left, this module and
its call in install.main can go.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass

from .platform import ok, step, warn


@dataclass(frozen=True)
class Move:
    """A file or directory, from where the former install had it to where
    the current one looks."""
    old: str
    new: str


OLD_UNIT = "/etc/systemd/system/hydroc-server.service"
OLD_TREE = "/opt/hydrocontrol"
SYSTEM_MOVES = (
    Move("/var/lib/hydroc", "/var/lib/openchassis"),
    Move("/etc/hydroc", "/etc/openchassis"),
    Move("/run/hydroc", "/run/openchassis"),
    Move("/var/cache/hydrocontrol", "/var/cache/openchassis"),
)
# The machine's store, inside its (moved) directory, with SQLite's side files.
STORE_DIR = "/var/lib/openchassis"
STORE_FILES = tuple(Move("hydroc.db" + s, "openchassis.db" + s)
                    for s in ("", "-wal", "-shm", "-journal"))
OLD_FILES = (
    "/usr/local/bin/hydrocontrol",
    "/usr/local/bin/hydrocontrol-tray",
    "/usr/share/applications/hydrocontrol.desktop",
    "/usr/share/icons/hicolor/scalable/apps/hydrocontrol.svg",
    "/etc/xdg/autostart/hydrocontrol-tray.desktop",
)
# Under the home of the user who ran sudo.
USER_MOVES = (
    Move(".config/hydroc", ".config/openchassis"),
    Move(".local/state/hydroc", ".local/state/openchassis"),
)
OLD_DMS_LINK = ".config/DankMaterialShell/plugins/hydroControl"
MATUGEN_CONFIG = ".config/matugen/config.toml"
OLD_MATUGEN_TABLE = re.compile(r"^\[templates\.hydrocontrol\][^\[]*", re.MULTILINE)


def _at(root: str, path: str) -> str:
    """`path` under `root` (tests give a temporary root; installs give /)."""
    return os.path.join(root, path.lstrip("/"))


def move_path(old: str, new: str) -> bool:
    """Move `old` to `new` if `old` is there and `new` isn't. True if moved."""
    if not os.path.lexists(old):
        return False
    if os.path.lexists(new):
        warn(f"{old} left in place: {new} is there already")
        return False
    os.makedirs(os.path.dirname(new), exist_ok=True)
    shutil.move(old, new)
    ok(f"{old} -> {new}")
    return True


def found(root: str = "/", home: str | None = None) -> bool:
    """Whether anything of an install under the former name is here."""
    paths = [OLD_UNIT, OLD_TREE, *OLD_FILES, *(m.old for m in SYSTEM_MOVES)]
    if any(os.path.lexists(_at(root, p)) for p in paths):
        return True
    return home is not None and any(
        os.path.lexists(os.path.join(home, m.old)) for m in USER_MOVES)


def stop_old_service(root: str = "/") -> None:
    """Stop, disable and remove the former unit, so its data is still."""
    unit = _at(root, OLD_UNIT)
    if not os.path.exists(unit):
        return
    subprocess.run(["systemctl", "disable", "--now", os.path.basename(unit)],
                   capture_output=True, text=True, check=False)
    os.remove(unit)
    subprocess.run(["systemctl", "daemon-reload"], capture_output=True, text=True, check=False)
    ok("hydroc-server stopped and removed")


def move_system_data(root: str = "/") -> None:
    """The service's directories, then the store's file within them."""
    for m in SYSTEM_MOVES:
        move_path(_at(root, m.old), _at(root, m.new))
    store = _at(root, STORE_DIR)
    for m in STORE_FILES:
        move_path(os.path.join(store, m.old), os.path.join(store, m.new))


def remove_old_files(root: str = "/") -> None:
    """The launchers, menu entries and icon, and the former deployed tree."""
    for p in OLD_FILES:
        path = _at(root, p)
        if os.path.lexists(path):
            os.remove(path)
            ok(f"{p} removed")
    tree = _at(root, OLD_TREE)
    if os.path.isfile(os.path.join(tree, "hydroc", "server", "main.py")):
        shutil.rmtree(tree)
        ok(f"{OLD_TREE} removed")
    elif os.path.lexists(tree):
        warn(f"{OLD_TREE} left in place: it doesn't look like a deployed copy")


def move_user_data(home: str) -> None:
    """The user's own: their settings and state, the DankMaterialShell link
    to the former tree, and matugen's table for its palette template."""
    for m in USER_MOVES:
        move_path(os.path.join(home, m.old), os.path.join(home, m.new))
    link = os.path.join(home, OLD_DMS_LINK)
    if os.path.islink(link):
        os.unlink(link)
        ok("the former DankMaterialShell plugin link removed")
    config = os.path.join(home, MATUGEN_CONFIG)
    if os.path.isfile(config):
        with open(config) as fh:
            text = fh.read()
        kept = OLD_MATUGEN_TABLE.sub("", text)
        if kept != text:
            with open(config, "w") as fh:
                fh.write(kept)
            ok("the former palette template removed from matugen's config")


def move_old_install(root: str = "/", home: str | None = None) -> None:
    """Everything above, in order, if anything of the former install is here."""
    if not found(root, home):
        return
    step("Moving the install made under the former name")
    stop_old_service(root)
    move_system_data(root)
    remove_old_files(root)
    if home is not None:
        move_user_data(home)
