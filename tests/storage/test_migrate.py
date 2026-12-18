# SPDX-License-Identifier: MIT
"""A section that was a JSON file before the store: read from the file
until the first write, which starts from it and moves it aside."""

import json
import os
import tempfile
import unittest
from unittest import mock

from hydroc.storage import stores
from hydroc.storage.base import StoreError
from hydroc.storage.jsonfile import JsonFileSection
from hydroc.storage.memory import MemoryStore
from hydroc.storage.migrate import MigratingSection


class MigratingTest(unittest.TestCase):

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = os.path.join(d.name, "profile.json")
        self.store = MemoryStore().section("profile")
        self.section = MigratingSection(self.store, JsonFileSection(self.path))

    def legacy(self, text: str) -> None:
        with open(self.path, "w") as fh:
            fh.write(text)

    def test_the_old_file_is_read_until_the_first_write(self):
        self.legacy(json.dumps({"a": 1}))
        self.assertEqual(self.section.read(), {"a": 1})
        self.assertEqual(self.store.read(), {})
        self.assertTrue(os.path.exists(self.path))

    def test_the_first_write_starts_from_it_and_moves_it_aside(self):
        self.legacy(json.dumps({"a": 1}))
        self.section.update(lambda d: {**d, "b": 2})
        self.assertEqual(self.store.read(), {"a": 1, "b": 2})
        self.assertFalse(os.path.exists(self.path))
        self.assertTrue(os.path.exists(self.path + ".bak"))

    def test_adopt_takes_it_in_once(self):
        self.legacy(json.dumps({"a": 1}))
        self.assertTrue(self.section.adopt())
        self.assertEqual(self.store.read(), {"a": 1})
        self.assertFalse(self.section.adopt())

    def test_a_section_with_data_ignores_the_old_file(self):
        self.store.write({"a": 2})
        self.legacy(json.dumps({"a": 1}))
        self.assertEqual(self.section.read(), {"a": 2})
        self.assertFalse(self.section.adopt())
        self.assertTrue(os.path.exists(self.path))

    def test_no_old_file_is_nothing_to_do(self):
        self.assertFalse(self.section.adopt())
        self.assertEqual(self.section.read(), {})

    def test_a_write_that_fails_leaves_the_old_file(self):
        self.legacy(json.dumps({"a": 1}))
        with self.assertRaises(ValueError):
            self.section.update(lambda d: (_ for _ in ()).throw(ValueError("no")))
        self.assertTrue(os.path.exists(self.path))
        self.assertEqual(self.store.read(), {})

    def test_a_broken_old_file_does_not_stop_writes(self):
        for bad in ("{not json", "[1, 2]"):
            self.legacy(bad)
            with self.assertRaises(StoreError):
                self.section.read()
            self.assertFalse(self.section.adopt())
        self.section.write({"b": 2})
        self.assertEqual(self.section.read(), {"b": 2})
        self.assertTrue(os.path.exists(self.path))


class PathsTest(unittest.TestCase):

    def test_the_users_file_is_under_xdg_state_home(self):
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": "/x/state"}):
            self.assertEqual(stores.user_path(), "/x/state/hydroc/user.db")
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": "", "HOME": "/home/u"}):
            self.assertEqual(stores.user_path(), "/home/u/.local/state/hydroc/user.db")

    def test_the_machines_file_is_under_var_lib(self):
        self.assertEqual(stores.open_machine_store().path, "/var/lib/hydroc/hydroc.db")


if __name__ == "__main__":
    unittest.main()
