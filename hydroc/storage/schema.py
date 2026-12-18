# SPDX-License-Identifier: MIT
"""
hydroc.storage.schema — the SQLite layout, as the steps that build it.

Each step is a list of statements, applied once, in order, from the file's
version (PRAGMA user_version) to the last, in the transaction of the write
that finds it behind: all of a step and its version, or none. Steps are
only ever added at the end and never changed once released. A file whose
version is past the last step came from a newer app and is refused.

The table is generic -- sections of keys with JSON values -- so a change to
what a concept keeps is no step here: its own class reshapes its section
(e.g. hydroc.core.profile_store.migrate_profile).
"""

from __future__ import annotations

MIGRATIONS: tuple[tuple[str, ...], ...] = (
    # 1: sections of keys, each value JSON.
    ("""CREATE TABLE entries (
            section TEXT NOT NULL,
            key     TEXT NOT NULL,
            value   TEXT NOT NULL,
            PRIMARY KEY (section, key))""",),
)

VERSION = len(MIGRATIONS)
