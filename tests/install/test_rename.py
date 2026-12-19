# SPDX-License-Identifier: MIT
"""install.rename: an install under the former name, moved, never overwritten."""
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from unittest import mock

from install import rename


def touch(path: str, text: str = "") -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(text)


class MoveOldInstallTest(unittest.TestCase):

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.home = os.path.join(self.root, "home", "u")
        os.makedirs(self.home)
        run = mock.patch.object(rename.subprocess, "run")
        self.run = run.start()
        self.addCleanup(run.stop)

    def at(self, path: str) -> str:
        return os.path.join(self.root, path.lstrip("/"))

    def read(self, path: str) -> str:
        with open(path) as fh:
            return fh.read()

    def test_nothing_of_the_former_install_is_nothing_done(self):
        rename.move_old_install(self.root, self.home)
        self.run.assert_not_called()
        self.assertEqual(os.listdir(self.root), ["home"])

    def test_the_store_moves_and_takes_its_new_name(self):
        touch(self.at("/var/lib/hydroc/hydroc.db"), "presets")
        touch(self.at("/var/lib/hydroc/found-at-boot.json"), "{}")
        rename.move_old_install(self.root, self.home)
        self.assertEqual(self.read(self.at("/var/lib/openchassis/openchassis.db")), "presets")
        self.assertTrue(os.path.exists(self.at("/var/lib/openchassis/found-at-boot.json")))
        self.assertFalse(os.path.exists(self.at("/var/lib/hydroc")))

    def test_the_old_service_stops_before_its_data_moves(self):
        touch(self.at(rename.OLD_UNIT))
        touch(self.at("/var/lib/hydroc/hydroc.db"))
        rename.move_old_install(self.root, self.home)
        self.assertEqual(self.run.call_args_list[0].args[0],
                         ["systemctl", "disable", "--now", "hydroc-server.service"])
        self.assertFalse(os.path.exists(self.at(rename.OLD_UNIT)))

    def test_a_taken_place_is_never_overwritten(self):
        touch(self.at("/etc/hydroc/profile.json.bak"), "old")
        touch(self.at("/etc/openchassis/profile.json.bak"), "new")
        rename.move_old_install(self.root, self.home)
        self.assertEqual(self.read(self.at("/etc/openchassis/profile.json.bak")), "new")
        self.assertEqual(self.read(self.at("/etc/hydroc/profile.json.bak")), "old")

    def test_launchers_entries_and_the_deployed_tree_go(self):
        for p in rename.OLD_FILES:
            touch(self.at(p))
        touch(self.at("/opt/hydrocontrol/hydroc/server/main.py"))
        rename.move_old_install(self.root, self.home)
        for p in (*rename.OLD_FILES, "/opt/hydrocontrol"):
            self.assertFalse(os.path.exists(self.at(p)), p)

    def test_a_tree_that_is_not_a_deployed_copy_stays(self):
        touch(self.at("/opt/hydrocontrol/notes.txt"))
        rename.move_old_install(self.root, self.home)
        self.assertTrue(os.path.exists(self.at("/opt/hydrocontrol/notes.txt")))

    def test_the_users_settings_move_and_the_old_shell_hooks_go(self):
        touch(os.path.join(self.home, ".config/hydroc/palette.css"), "p")
        os.makedirs(os.path.join(self.home, ".config/DankMaterialShell/plugins"))
        os.symlink("/opt/hydrocontrol/desktop/plugins/dms",
                   os.path.join(self.home, rename.OLD_DMS_LINK))
        touch(os.path.join(self.home, rename.MATUGEN_CONFIG),
              "[config]\n\n[templates.hydrocontrol]\ninput_path = 'x'\n\n[templates.other]\na = 1\n")
        rename.move_old_install(self.root, self.home)
        self.assertEqual(self.read(os.path.join(self.home, ".config/openchassis/palette.css")), "p")
        self.assertFalse(os.path.lexists(os.path.join(self.home, rename.OLD_DMS_LINK)))
        text = self.read(os.path.join(self.home, rename.MATUGEN_CONFIG))
        self.assertNotIn("hydrocontrol", text)
        self.assertIn("[templates.other]", text)


if __name__ == "__main__":
    unittest.main()


class RenameLightbarKeysTest(unittest.TestCase):
    """The profile's chin_* keys take their lightbar_* names."""

    def setUp(self):
        self.root = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.root, "var/lib/openchassis"))
        self.db = os.path.join(self.root, "var/lib/openchassis/openchassis.db")
        with closing(sqlite3.connect(self.db)) as con, con:
            con.execute("CREATE TABLE entries (section TEXT NOT NULL, key TEXT NOT NULL, "
                        "value TEXT NOT NULL, PRIMARY KEY (section, key))")

    def put(self, section: str, key: str, value: str) -> None:
        with closing(sqlite3.connect(self.db)) as con, con:
            con.execute("INSERT INTO entries VALUES (?, ?, ?)", (section, key, value))

    def rows(self) -> dict:
        with closing(sqlite3.connect(self.db)) as con:
            return {(s, k): v for s, k, v in con.execute("SELECT * FROM entries")}

    def test_the_keys_take_their_new_names_and_keep_their_values(self):
        self.put("profile", "chin_mode", '"wave"')
        self.put("profile", "chin_brightness", "40")
        self.put("profile", "kb_brightness", "2")
        rename.move_old_install(self.root)
        self.assertEqual(self.rows(), {("profile", "lightbar_mode"): '"wave"',
                                       ("profile", "lightbar_brightness"): "40",
                                       ("profile", "kb_brightness"): "2"})

    def test_a_new_key_already_saved_is_kept(self):
        self.put("profile", "chin_mode", '"wave"')
        self.put("profile", "lightbar_mode", '"static"')
        rename.rename_lightbar_keys(self.root)
        self.assertEqual(self.rows(), {("profile", "lightbar_mode"): '"static"'})

    def test_other_sections_and_a_second_run_are_left_alone(self):
        self.put("dock", "chin_mode", '"x"')
        self.put("profile", "chin_speed", "3")
        rename.rename_lightbar_keys(self.root)
        rename.rename_lightbar_keys(self.root)
        self.assertEqual(self.rows(), {("dock", "chin_mode"): '"x"',
                                       ("profile", "lightbar_speed"): "3"})

    def test_no_store_is_nothing_done(self):
        os.remove(self.db)
        rename.rename_lightbar_keys(self.root)
        self.assertFalse(os.path.exists(self.db))
