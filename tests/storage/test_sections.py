# SPDX-License-Identifier: MIT
"""What every Section does, whichever keeps it: read whole, replaced whole,
changed in one step that a failing change leaves untouched."""

import os
import tempfile
import threading
import unittest
from unittest import mock

from engine.storage import stores
from engine.storage.jsonfile import JsonFileSection
from engine.storage.memory import MemoryStore
from engine.storage.sqlite import SqliteStore


class Contract:
    """Mixed into a TestCase whose `make()` returns an empty Section."""

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = d.name
        self.section = self.make()

    def test_nothing_written_reads_empty(self):
        self.assertEqual(self.section.read(), {})

    def test_what_is_written_reads_back_in_its_order(self):
        data = {"b": 1, "a": [1, 2], "c": {"x": None}, "d": "s"}
        self.assertEqual(self.section.write(data), self.section.where)
        back = self.section.read()
        self.assertEqual(back, data)
        self.assertEqual(list(back), ["b", "a", "c", "d"])

    def test_a_write_drops_the_keys_it_has_not(self):
        self.section.write({"a": 1, "b": 2})
        self.section.write({"b": 3})
        self.assertEqual(self.section.read(), {"b": 3})

    def test_update_keeps_what_the_change_returns(self):
        self.section.write({"a": 1})
        kept = self.section.update(lambda p: {**p, "b": 2})
        self.assertEqual(kept, {"a": 1, "b": 2})
        self.assertEqual(self.section.read(), kept)

    def test_a_change_that_raises_leaves_it_as_it_was(self):
        self.section.write({"a": 1})

        def bad(p):
            p["a"] = 2
            raise ValueError("no")

        with self.assertRaises(ValueError):
            self.section.update(bad)
        self.assertEqual(self.section.read(), {"a": 1})

    def test_what_a_reader_holds_is_its_own(self):
        self.section.write({"a": {"b": 1}})
        got = self.section.read()
        got["a"]["b"] = 9
        self.assertEqual(self.section.read(), {"a": {"b": 1}})

    def test_two_changes_at_once_in_a_process_both_stay(self):
        self.section.write({"n": 0})
        errors = []

        def bump():
            try:
                for _ in range(25):
                    self.section.update(lambda p: {**p, "n": p["n"] + 1})
            except Exception as e:                       # noqa: BLE001
                errors.append(e)

        threads = [threading.Thread(target=bump) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        self.assertEqual(self.section.read(), {"n": 100})


class SqliteContractTest(Contract, unittest.TestCase):
    def make(self):
        return SqliteStore(os.path.join(self.dir, "sub", "openchassis.db")).section("profile")


class JsonFileContractTest(Contract, unittest.TestCase):
    def make(self):
        return JsonFileSection(os.path.join(self.dir, "sub", "profile.json"))


class MemoryContractTest(Contract, unittest.TestCase):
    def make(self):
        return MemoryStore().section("profile")


class StoresTest(unittest.TestCase):

    def test_sections_of_a_store_are_apart(self):
        with tempfile.TemporaryDirectory() as d:
            for store in (SqliteStore(os.path.join(d, "x.db")), MemoryStore()):
                store.section("profile").write({"a": 1})
                store.section("dock").write({"a": 2})
                self.assertEqual(store.section("profile").read(), {"a": 1})
                self.assertEqual(store.section("dock").read(), {"a": 2})

    def test_the_users_file_is_under_xdg_state_home(self):
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": "/x/state"}):
            self.assertEqual(stores.user_path(), "/x/state/openchassis/user.db")
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": "", "HOME": "/home/u"}):
            self.assertEqual(stores.user_path(), "/home/u/.local/state/openchassis/user.db")

    def test_the_machines_file_is_under_var_lib(self):
        self.assertEqual(stores.open_machine_store().path, "/var/lib/openchassis/openchassis.db")


if __name__ == "__main__":
    unittest.main()
