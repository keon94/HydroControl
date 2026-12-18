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

from hydroc.server.daemon import UiBuild
from tests.ui.test_native_ui import ui


class UiBuildTest(unittest.TestCase):

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.build = UiBuild(self.dir.name)

    def write(self, text, mtime, page="legacy"):
        path = os.path.join(self.dir.name, page, "index.html")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            fh.write(text)
        os.utime(path, ns=(mtime, mtime))

    def test_it_follows_the_file(self):
        self.write("<p>one</p>", 1_000_000_000)
        one = self.build.get()
        self.assertEqual(self.build.get(), one)
        self.write("<p>two</p>", 2_000_000_000)
        self.assertNotEqual(self.build.get(), one)

    def test_and_the_new_pages_build(self):
        self.write("<p>one</p>", 1_000_000_000)
        one = self.build.get()
        self.write('<script src="./assets/index-a.js">', 1_000_000_000, page="dist")
        two = self.build.get()
        self.assertNotEqual(two, one)
        self.write('<script src="./assets/index-b.js">', 2_000_000_000, page="dist")
        self.assertNotEqual(self.build.get(), two)

    def test_no_page_no_build(self):
        self.assertIsNone(self.build.get())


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
