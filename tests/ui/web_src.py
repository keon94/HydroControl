# SPDX-License-Identifier: MIT
"""The page's sources (web/src), for the checks on what it says and wires
that a unit test of its functions can't make: the words a card shows, the
fields a request carries, the CSS the window's theme relies on.

Its computations are tested where they live, by vitest (web/src/**/*.test.ts).
"""

import os

from tests import REPO_ROOT

WEB_SRC = os.path.join(REPO_ROOT, "web", "src")


def read(rel: str) -> str:
    """One file under web/src, e.g. "battery/ThresholdCard.svelte"."""
    with open(os.path.join(WEB_SRC, rel), encoding="utf-8") as fh:
        return fh.read()


def sources(sub: str = "") -> str:
    """Every component, module and stylesheet under web/src/`sub` (tests
    left out), as one text."""
    out = []
    for top, _dirs, names in sorted(os.walk(os.path.join(WEB_SRC, sub))):
        for name in sorted(names):
            if name.endswith((".svelte", ".ts", ".css")) and not name.endswith(".test.ts"):
                with open(os.path.join(top, name), encoding="utf-8") as fh:
                    out.append(fh.read())
    return "\n".join(out)
