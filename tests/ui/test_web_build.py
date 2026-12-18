# SPDX-License-Identifier: MIT
"""web/dist/ is committed, so a bundle or a checkout without node still
serves the page. Its build stamps it with a hash of what it was made from
(web/build/source-stamp.ts); this recomputes the hash, so a source changed
without `make web` fails here instead of shipping a stale page."""

import hashlib
import json
import os
import re
import unittest

WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "web")
STAMPER = os.path.join(WEB, "build", "source-stamp.ts")


def inputs() -> list[str]:
    """The build's inputs, as source-stamp.ts lists them: one list, read by
    both sides."""
    with open(STAMPER, encoding="utf-8") as fh:
        block = re.search(r"export const INPUTS = \[(.*?)\];", fh.read(), re.S)
    assert block, "source-stamp.ts no longer declares INPUTS"
    return re.findall(r'"([^"]+)"', block.group(1))


def files_under(path: str) -> list[str]:
    """Every file under web/`path` (or the file itself), relative to web/."""
    full = os.path.join(WEB, path)
    if os.path.isfile(full):
        return [path]
    out = []
    for top, _dirs, names in os.walk(full):
        out += [os.path.relpath(os.path.join(top, n), WEB).replace(os.sep, "/") for n in names]
    return out


def source_hash() -> str:
    """The same hash the build writes: sorted paths, each with its sha256."""
    whole = hashlib.sha256()
    for rel in sorted(f for p in inputs() for f in files_under(p)):
        with open(os.path.join(WEB, rel), "rb") as fh:
            one = hashlib.sha256(fh.read()).hexdigest()
        whole.update(f"{rel}\n{one}\n".encode())
    return whole.hexdigest()


class WebBuild(unittest.TestCase):

    def test_dist_was_built_from_these_sources(self):
        with open(os.path.join(WEB, "dist", "source.json"), encoding="utf-8") as fh:
            built = json.load(fh)["sha256"]
        self.assertEqual(built, source_hash(),
                         "web/dist is older than its sources: run `make web` and commit dist/")

    def test_the_build_is_a_page(self):
        self.assertTrue(os.path.isfile(os.path.join(WEB, "dist", "index.html")))

    def test_inputs_are_listed(self):
        self.assertIn("src", inputs())
        self.assertIn("package-lock.json", inputs())


if __name__ == "__main__":
    unittest.main()
