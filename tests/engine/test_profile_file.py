# SPDX-License-Identifier: MIT
"""The saved profile (ProfileStore): the defaults until anything is kept,
renamed keys folded in, the file from before the store read until it is
taken in, and a JSON file written whole where one is given (--profile)."""

import json
import os
import stat
import tempfile
import unittest
from unittest import mock

from hydroc.core import profile_store
from hydroc.core.profile_store import DEFAULT_PROFILE, DEFAULTS, ProfileStore
from hydroc.storage import files
from hydroc.storage.jsonfile import JsonFileSection
from hydroc.storage.memory import MemoryStore
from hydroc.storage.migrate import MigratingSection


class Base(unittest.TestCase):

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = d.name
        self.section = MemoryStore().section("profile")
        self.legacy_path = os.path.join(d.name, "profile.json")
        self.kept = ProfileStore(MigratingSection(self.section,
                                                  JsonFileSection(self.legacy_path)))

    def write_legacy(self, data: dict) -> None:
        with open(self.legacy_path, "w") as fh:
            json.dump(data, fh)


class ProfileStoreTest(Base):

    def test_nothing_kept_is_the_defaults(self):
        self.assertEqual(self.kept.load(), (DEFAULT_PROFILE, DEFAULTS))

    def test_what_is_kept_is_what_loads(self):
        self.kept.save({"native_mode": "beast"})
        self.assertEqual(self.kept.load(), ({"native_mode": "beast"}, "memory#profile"))

    def test_a_renamed_key_is_folded_in_and_healed(self):
        self.section.write({"cpu_power_limit": 45})
        self.assertEqual(self.kept.load()[0], {"cpu_pl1": 45})
        self.assertEqual(self.section.read(), {"cpu_pl1": 45})

    def test_an_update_starts_from_the_defaults_when_nothing_is_kept(self):
        self.kept.update(lambda p: {**p, "native_mode": "beast"})
        self.assertEqual(self.section.read(), {**DEFAULT_PROFILE, "native_mode": "beast"})

    def test_an_update_folds_renamed_keys_in(self):
        self.section.write({"cpu_power_limit": 45})
        self.kept.update(lambda p: {**p, "x": 1})
        self.assertEqual(self.section.read(), {"cpu_pl1": 45, "x": 1})

    def test_the_old_file_is_read_until_it_is_taken_in(self):
        self.write_legacy({"native_mode": "office"})
        self.assertEqual(self.kept.load(), ({"native_mode": "office"}, "memory#profile"))
        self.assertTrue(os.path.exists(self.legacy_path))
        self.assertTrue(self.kept.adopt_legacy())
        self.assertEqual(self.kept.load(), ({"native_mode": "office"}, "memory#profile"))
        self.assertFalse(os.path.exists(self.legacy_path))
        self.assertFalse(self.kept.adopt_legacy())

    def test_an_unreadable_profile_is_a_system_exit(self):
        with open(self.legacy_path, "w") as fh:
            fh.write("{bad")
        with self.assertRaises(SystemExit) as caught:
            self.kept.load()
        self.assertIn(self.legacy_path, str(caught.exception))

    def test_a_path_given_is_that_json_file(self):
        path = os.path.join(self.dir, "mine.json")
        kept = profile_store.open_profile_store(path)
        self.assertEqual(kept.save({"a": 1}), path)
        self.assertEqual(kept.load(), ({"a": 1}, path))

    def test_the_shared_one_is_the_machines_store(self):
        self.assertEqual(profile_store.open_profile_store().where,
                         "/var/lib/hydroc/hydroc.db#profile")


class SavedWholeTest(unittest.TestCase):
    """A JSON file (--profile) is written beside itself and moved over it:
    a reader finds the old file or the new one, never half of one."""

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = d.name
        self.path = os.path.join(d.name, "profile.json")
        self.kept = profile_store.open_profile_store(self.path)
        self.kept.save({"old": 1})

    def test_a_reader_mid_save_finds_the_old_file(self):
        seen = []
        dump = json.dump

        def read_while_writing(obj, fh, **kw):
            seen.append(self.kept.load()[0])
            dump(obj, fh, **kw)

        with mock.patch.object(files.json, "dump", side_effect=read_while_writing):
            self.kept.save({"new": 2})
        self.assertEqual(seen, [{"old": 1}])
        self.assertEqual(self.kept.load()[0], {"new": 2})

    def test_a_failed_save_leaves_the_file_and_no_litter(self):
        with mock.patch.object(files.json, "dump", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.kept.save({"new": 2})
        self.assertEqual(self.kept.load()[0], {"old": 1})
        self.assertEqual(os.listdir(self.dir), ["profile.json"])

    def test_the_files_permissions_are_kept(self):
        os.chmod(self.path, 0o640)
        self.kept.save({"new": 2})
        self.assertEqual(stat.S_IMODE(os.stat(self.path).st_mode), 0o640)

    def test_a_new_file_is_readable_by_all(self):
        fresh = os.path.join(self.dir, "sub", "profile.json")
        profile_store.open_profile_store(fresh).save({"a": 1})
        self.assertEqual(stat.S_IMODE(os.stat(fresh).st_mode), 0o644)


if __name__ == "__main__":
    unittest.main()
