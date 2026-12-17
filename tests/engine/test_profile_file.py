# SPDX-License-Identifier: MIT
"""The profile file: saved whole or not at all.

The service saves it while a window may be reading it (a power change
puts a preset in force while the page polls). A reader must find the old
file or the new one, never an empty or half-written one.
"""

import json
import os
import stat
import tempfile
import unittest
from unittest import mock

from hydroc.core import profile_store
from hydroc.core import files


class SavedWholeTest(unittest.TestCase):

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = d.name
        self.path = os.path.join(d.name, "profile.json")
        profile_store.save_profile({"old": 1}, self.path)

    def test_a_reader_mid_save_finds_the_old_file(self):
        seen = []
        dump = json.dump

        def read_while_writing(obj, fh, **kw):
            seen.append(profile_store.load_profile(self.path)[0])
            dump(obj, fh, **kw)

        with mock.patch.object(files.json, "dump", side_effect=read_while_writing):
            profile_store.save_profile({"new": 2}, self.path)
        self.assertEqual(seen, [{"old": 1}])
        self.assertEqual(profile_store.load_profile(self.path)[0], {"new": 2})

    def test_a_failed_save_leaves_the_file_and_no_litter(self):
        with mock.patch.object(files.json, "dump", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                profile_store.save_profile({"new": 2}, self.path)
        self.assertEqual(profile_store.load_profile(self.path)[0], {"old": 1})
        self.assertEqual(os.listdir(self.dir), ["profile.json"])

    def test_the_files_permissions_are_kept(self):
        os.chmod(self.path, 0o640)
        profile_store.save_profile({"new": 2}, self.path)
        self.assertEqual(stat.S_IMODE(os.stat(self.path).st_mode), 0o640)

    def test_a_new_file_is_readable_by_all(self):
        fresh = os.path.join(self.dir, "sub", "profile.json")
        profile_store.save_profile({"a": 1}, fresh)
        self.assertEqual(stat.S_IMODE(os.stat(fresh).st_mode), 0o644)


if __name__ == "__main__":
    unittest.main()
