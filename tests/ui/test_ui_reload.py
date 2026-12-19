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

from engine.server.daemon import UiBuild


class UiBuildTest(unittest.TestCase):

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.build = UiBuild(self.dir.name)

    def write(self, text, mtime):
        path = os.path.join(self.dir.name, "dist", "index.html")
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

    def test_a_new_build_names_new_assets(self):
        self.write('<script src="./assets/index-a.js">', 1_000_000_000)
        one = self.build.get()
        self.write('<script src="./assets/index-b.js">', 2_000_000_000)
        self.assertNotEqual(self.build.get(), one)

    def test_no_page_no_build(self):
        self.assertIsNone(self.build.get())


if __name__ == "__main__":
    unittest.main()
