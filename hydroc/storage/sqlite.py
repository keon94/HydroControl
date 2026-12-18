# SPDX-License-Identifier: MIT
"""
hydroc.storage.sqlite — Store and Section over a SQLite file: one table of
(section, key, JSON value).

A change is one transaction that holds the file's write lock from the read
to the write, so two changes at once -- a route and a power event in the
service, or the command line beside it -- can't undo each other, and a
reader finds a section as it was or as it is, never half.

Readers open the file read-only, so a user can read the machine's file.
SQLite's default rollback journal rather than WAL: a WAL reader has to
write the -shm file beside the database, which a user can't do in root's
folder, and the app writes too seldom to need WAL.
"""

from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from urllib.parse import quote

from vendors.compat import override

from hydroc.storage import schema
from hydroc.storage.base import Section, Store, StoreError

BUSY_TIMEOUT_S = 5.0         # how long a writer waits for another's commit


class SqliteStore(Store):
    """One SQLite file of sections."""

    def __init__(self, path: str) -> None:
        self.path = path

    @override
    def section(self, name: str) -> SqliteSection:
        return SqliteSection(self, name)

    @contextmanager
    def reading(self) -> Iterator[sqlite3.Connection | None]:
        """A read-only connection, or None while there's no file or no
        table in it yet."""
        if not os.path.exists(self.path):
            yield None
            return
        try:
            con = sqlite3.connect(f"file:{quote(self.path)}?mode=ro", uri=True,
                                  timeout=BUSY_TIMEOUT_S)
        except sqlite3.Error as e:
            raise StoreError(f"{self.path}: {e}") from e
        try:
            if con.execute("SELECT 1 FROM sqlite_master WHERE name = 'entries'").fetchone():
                yield con
            else:
                yield None
        except sqlite3.Error as e:
            raise StoreError(f"{self.path}: {e}") from e
        finally:
            con.close()

    @contextmanager
    def writing(self) -> Iterator[sqlite3.Connection]:
        """A connection holding the file's write lock: committed when the
        block ends, rolled back if it raises."""
        try:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            con = sqlite3.connect(self.path, timeout=BUSY_TIMEOUT_S, isolation_level=None)
        except (OSError, sqlite3.Error) as e:
            raise StoreError(f"{self.path}: {e}") from e
        try:
            con.execute("BEGIN IMMEDIATE")
            self._prepare(con)
            yield con
            con.execute("COMMIT")
        except sqlite3.Error as e:
            con.rollback()
            raise StoreError(f"{self.path}: {e}") from e
        except BaseException:
            con.rollback()
            raise
        finally:
            con.close()

    def _prepare(self, con: sqlite3.Connection) -> None:
        """The layout brought up to date (hydroc.storage.schema), in the
        write's own transaction; a file from a newer app refused."""
        version = con.execute("PRAGMA user_version").fetchone()[0]
        if version > schema.VERSION:
            raise sqlite3.DatabaseError(
                f"layout {version} is newer than this app's {schema.VERSION}")
        for number, step in enumerate(schema.MIGRATIONS[version:], start=version + 1):
            for statement in step:
                con.execute(statement)
            con.execute(f"PRAGMA user_version = {number}")


class SqliteSection(Section):
    """A section of a SqliteStore: its rows of the table."""

    def __init__(self, store: SqliteStore, name: str) -> None:
        self._store = store
        self._name = name

    @property
    @override
    def where(self) -> str:
        return f"{self._store.path}#{self._name}"

    @override
    def read(self) -> dict:
        with self._store.reading() as con:
            return {} if con is None else self._rows(con)

    @override
    def update(self, change: Callable[[dict], dict]) -> dict:
        with self._store.writing() as con:
            old = self._rows(con)
            new = change(dict(old))
            self._put(con, old, new)
        return new

    def _rows(self, con: sqlite3.Connection) -> dict:
        rows = con.execute("SELECT key, value FROM entries WHERE section = ? ORDER BY rowid",
                           (self._name,))
        return {k: json.loads(v) for k, v in rows}

    def _put(self, con: sqlite3.Connection, old: dict, new: dict) -> None:
        """Write the keys that changed and drop the ones that went."""
        gone = [(self._name, k) for k in old if k not in new]
        con.executemany("DELETE FROM entries WHERE section = ? AND key = ?", gone)
        changed = [(self._name, k, json.dumps(v)) for k, v in new.items()
                   if k not in old or old[k] != v]
        con.executemany("INSERT INTO entries (section, key, value) VALUES (?, ?, ?) "
                        "ON CONFLICT (section, key) DO UPDATE SET value = excluded.value",
                        changed)
