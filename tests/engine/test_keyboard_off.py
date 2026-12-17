# SPDX-License-Identifier: MIT
"""The keyboard's Off: dark, and recorded as level 0 so battery lighting and
waking leave it so."""

import unittest
from unittest import mock

from hydroc import server
from hydroc.lighting import rgb


class KeyboardOff(unittest.TestCase):

    def test_turning_off_asks_the_keyboard(self):
        kbd = mock.Mock()
        with mock.patch.object(rgb, "_keyboard", return_value=kbd):
            self.assertEqual(rgb.turn_off(), {"ok": True})
        kbd.turn_off.assert_called_once_with()

    def test_a_missing_keyboard_says_so(self):
        with mock.patch.object(rgb, "_keyboard", side_effect=RuntimeError("no 8291")):
            self.assertEqual(rgb.turn_off(), {"ok": False, "error": "no 8291"})

    def test_off_is_remembered_as_level_zero(self):
        saved = {}
        with mock.patch.object(server, "load_profile", return_value=({"kb_brightness": 34}, None)), \
                mock.patch.object(server, "save_profile", side_effect=saved.update):
            server._remember_kb_brightness({"ok": True}, 0)
        self.assertEqual(saved["kb_brightness"], 0)


if __name__ == "__main__":
    unittest.main()
