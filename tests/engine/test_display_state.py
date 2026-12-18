# SPDX-License-Identifier: MIT
"""The display modes kept in the user's store."""

import os
import tempfile
import unittest
from unittest import mock

from hydroc.display import colormodes, daemon
from hydroc.storage.memory import MemoryStore


class DisplayStateTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        mock.patch.dict(os.environ, {"XDG_STATE_HOME": os.path.join(self.tmp, "state")}).start()
        self.addCleanup(mock.patch.stopall)

    def test_nothing_kept_is_a_new_state(self):
        self.assertEqual(daemon.load_state(MemoryStore().section("display")),
                         colormodes.new_state())

    def test_a_kept_state_comes_back(self):
        kept = MemoryStore().section("display")
        state = colormodes.new_state()
        state["mode"] = next(m for m in colormodes.MODES if m != state["mode"])
        daemon.save_state(state, kept)
        self.assertEqual(daemon.load_state(kept), state)

    def test_kept_in_the_users_store(self):
        state = colormodes.new_state()
        state["mode"] = next(m for m in colormodes.MODES if m != state["mode"])
        daemon.save_state(state)
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "state", "hydroc", "user.db")))
        self.assertEqual(daemon.load_state(), state)


if __name__ == "__main__":
    unittest.main()
