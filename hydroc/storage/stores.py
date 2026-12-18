# SPDX-License-Identifier: MIT
"""
hydroc.storage.stores — the app's two stores: the machine's, which the
service writes as root and anyone may read, and each user's, which root
never touches. Both SQLite.
"""

from __future__ import annotations

import os

from hydroc.storage import consts_storage
from hydroc.storage.base import Section, Store
from hydroc.storage.jsonfile import JsonFileSection
from hydroc.storage.migrate import MigratingSection
from hydroc.storage.sqlite import SqliteStore


def user_path() -> str:
    """The user's file: $XDG_STATE_HOME/hydroc/user.db, ~/.local/state by
    default -- the XDG place for what an app keeps between runs."""
    base = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    return os.path.join(base, consts_storage.USER_DIR, consts_storage.USER_FILE)


def user_config_path(name: str) -> str:
    """`name` under $XDG_CONFIG_HOME (~/.config): where a user's files
    were kept before the store."""
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, name)


def open_machine_store() -> Store:
    return SqliteStore(consts_storage.MACHINE_DB)


def open_user_store() -> Store:
    return SqliteStore(user_path())


def open_machine_section(name: str, *, legacy: str | None = None) -> Section:
    """Section `name` of the machine's store; read from the JSON file
    `legacy` until it is first written, if it was one before the store."""
    return _migrating(open_machine_store().section(name), legacy)


def open_user_section(name: str, *, legacy: str | None = None) -> Section:
    """Section `name` of this user's store, as open_machine_section."""
    return _migrating(open_user_store().section(name), legacy)


def _migrating(section: Section, legacy: str | None) -> Section:
    return section if legacy is None else MigratingSection(section, JsonFileSection(legacy))
