# SPDX-License-Identifier: MIT
"""A window open across an update reloads onto the new page.

The app window keeps the page it loaded for as long as it stays open. After
an update it ran the old page against the new daemon: the new Presets row
never appeared, and its clicks went to the old routes. The daemon now says
which page it serves, and the page reloads when that isn't itself.
"""

import os
import tempfile
import unittest
from unittest import mock

from hydroc import server
from tests.ui.test_native_ui import ui


class UiBuildTest(unittest.TestCase):

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        p = mock.patch.object(server, "UI_DIR", self.dir.name)
        p.start()
        self.addCleanup(p.stop)
        server._ui_seen.clear()
        self.addCleanup(server._ui_seen.clear)
        self.page = os.path.join(self.dir.name, "index.html")

    def write(self, text, mtime):
        with open(self.page, "w") as fh:
            fh.write(text)
        os.utime(self.page, ns=(mtime, mtime))

    def test_it_follows_the_file(self):
        self.write("<p>one</p>", 1_000_000_000)
        one = server.ui_build()
        self.assertEqual(server.ui_build(), one)
        self.write("<p>two</p>", 2_000_000_000)
        self.assertNotEqual(server.ui_build(), one)

    def test_no_page_no_build(self):
        self.assertIsNone(server.ui_build())


class PageTest(unittest.TestCase):

    def setUp(self):
        self.src = ui()

    def test_the_page_compares_the_build_it_was_loaded_with(self):
        i = self.src.index("async function refreshState")
        body = self.src[i:i + 900]
        self.assertIn("d.ui!==S.ui", body)
        self.assertIn("location.reload()", body)

    def test_it_doesnt_reload_over_an_edit(self):
        self.assertIn("S.uiStale&&!unsaved()", self.src)
        i = self.src.index("function unsaved")
        for draft in ("S.fanDraft", "S.naming", "S.presetDraft", "S.tccDraft"):
            self.assertIn(draft, self.src[i:i + 200])

    def test_a_banner_offers_it_meanwhile(self):
        self.assertIn('id="uireload"', self.src)


if __name__ == "__main__":
    unittest.main()
