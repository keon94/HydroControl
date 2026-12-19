# SPDX-License-Identifier: MIT
"""The SQLite store: its layout built by steps, a reader that needs no
write access, and changes from separate connections that both stay."""

import multiprocessing
import os
import sqlite3
import stat
import tempfile
import unittest
from unittest import mock

from engine.storage import schema
from engine.storage.base import StoreError
from engine.storage.sqlite import SqliteStore


def _bump(path: str, times: int) -> None:
    section = SqliteStore(path).section("profile")
    for _ in range(times):
        section.update(lambda p: {**p, "n": p.get("n", 0) + 1})


class Base(unittest.TestCase):

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = d.name
        self.path = os.path.join(d.name, "sub", "openchassis.db")
        self.store = SqliteStore(self.path)
        self.profile = self.store.section("profile")

    def version(self) -> int:
        con = sqlite3.connect(self.path)
        try:
            return con.execute("PRAGMA user_version").fetchone()[0]
        finally:
            con.close()


class FileTest(Base):

    def test_reading_makes_no_file(self):
        self.assertEqual(self.profile.read(), {})
        self.assertFalse(os.path.exists(self.path))

    def test_where_names_the_file_and_the_section(self):
        self.assertEqual(self.profile.where, f"{self.path}#profile")

    def test_a_file_that_is_not_a_database_is_a_store_error(self):
        os.makedirs(os.path.dirname(self.path))
        with open(self.path, "w") as fh:
            fh.write("not sqlite " * 100)
        with self.assertRaises(StoreError):
            self.profile.read()
        with self.assertRaises(StoreError):
            self.profile.write({})

    def test_a_reader_needs_no_write_access(self):
        """The command line reads the machine's file as a user, in a folder
        it can't write: no journal, no lock file of its own."""
        self.profile.write({"a": 1})
        folder = os.path.dirname(self.path)
        os.chmod(self.path, 0o444)
        os.chmod(folder, 0o555)
        self.addCleanup(os.chmod, folder, 0o755)
        self.assertEqual(self.profile.read(), {"a": 1})
        self.assertEqual(os.listdir(folder), ["openchassis.db"])

    def test_the_file_is_readable_by_all(self):
        old = os.umask(0o022)
        try:
            self.profile.write({"a": 1})
        finally:
            os.umask(old)
        self.assertTrue(stat.S_IMODE(os.stat(self.path).st_mode) & 0o004)

    def test_changes_from_two_processes_both_stay(self):
        self.profile.write({"n": 0})
        ctx = multiprocessing.get_context("spawn")
        procs = [ctx.Process(target=_bump, args=(self.path, 20)) for _ in range(3)]
        for p in procs:
            p.start()
        for p in procs:
            p.join(60)
        self.assertEqual([p.exitcode for p in procs], [0, 0, 0])
        self.assertEqual(self.profile.read(), {"n": 60})


class SchemaTest(Base):

    def test_the_first_write_builds_the_layout_to_the_last_step(self):
        self.profile.write({"a": 1})
        self.assertEqual(self.version(), schema.VERSION)

    def test_each_missing_step_runs_once_in_order(self):
        self.profile.write({"a": 1})
        steps = (*schema.MIGRATIONS,
                 ("CREATE TABLE seen (n INTEGER)", "INSERT INTO seen VALUES (2)"),
                 ("INSERT INTO seen VALUES (3)",))
        with mock.patch.object(schema, "MIGRATIONS", steps), \
                mock.patch.object(schema, "VERSION", len(steps)):
            self.profile.write({"a": 2})
            self.profile.write({"a": 3})
        con = sqlite3.connect(self.path)
        try:
            self.assertEqual(con.execute("SELECT n FROM seen").fetchall(), [(2,), (3,)])
        finally:
            con.close()
        self.assertEqual(self.version(), len(steps))
        self.assertEqual(self.profile.read(), {"a": 3})

    def test_a_failing_step_leaves_the_file_as_it_was(self):
        self.profile.write({"a": 1})
        steps = (*schema.MIGRATIONS, ("CREATE TABLE ok (n INTEGER)", "NOT SQL"))
        with mock.patch.object(schema, "MIGRATIONS", steps), \
                mock.patch.object(schema, "VERSION", len(steps)), \
                self.assertRaises(StoreError):
            self.profile.write({"a": 2})
        self.assertEqual(self.version(), schema.VERSION)
        self.assertEqual(self.profile.read(), {"a": 1})
        con = sqlite3.connect(self.path)
        try:
            self.assertIsNone(con.execute(
                "SELECT 1 FROM sqlite_master WHERE name = 'ok'").fetchone())
        finally:
            con.close()

    def test_a_file_from_a_newer_app_is_refused_and_left_alone(self):
        self.profile.write({"a": 1})
        con = sqlite3.connect(self.path)
        con.execute(f"PRAGMA user_version = {schema.VERSION + 1}")
        con.close()
        with self.assertRaises(StoreError):
            self.profile.write({"a": 2})
        self.assertEqual(self.profile.read(), {"a": 1})


if __name__ == "__main__":
    unittest.main()
