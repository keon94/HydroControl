# SPDX-License-Identifier: MIT
"""
engine.storage.stores — the app's two stores: the machine's, which the
service writes as root and anyone may read, and each user's, which root
never touches. Both SQLite.
"""

from __future__ import annotations

import os

from engine.storage import consts_storage
from engine.storage.base import Section, Store
from engine.storage.sqlite import SqliteStore


def user_path() -> str:
    """The user's file: $XDG_STATE_HOME/openchassis/user.db, ~/.local/state by
    default -- the XDG place for what an app keeps between runs."""
    base = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    return os.path.join(base, consts_storage.USER_DIR, consts_storage.USER_FILE)


def open_machine_store() -> Store:
    return SqliteStore(consts_storage.MACHINE_DB)


def open_user_store() -> Store:
    return SqliteStore(user_path())


def open_machine_section(name: str) -> Section:
    """Section `name` of the machine's store."""
    return open_machine_store().section(name)


def open_user_section(name: str) -> Section:
    """Section `name` of this user's store."""
    return open_user_store().section(name)
