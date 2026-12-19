# SPDX-License-Identifier: MIT
"""The keyboard's Off: dark, and recorded as level 0 so battery lighting and
waking leave it so."""

import unittest
from unittest import mock

from engine.lighting import rgb
from engine.server.routes.lighting import _remember_brightness
from tests.engine.daemon_stub import make_daemon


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
        d = make_daemon(hw=mock.Mock(), profile={"kb_brightness": 34})
        _remember_brightness(d, {"ok": True}, 0)
        self.assertEqual(d.profiles.profile["kb_brightness"], 0)


if __name__ == "__main__":
    unittest.main()
