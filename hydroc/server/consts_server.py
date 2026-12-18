# SPDX-License-Identifier: MIT
"""hydroc.server.consts_server — where the daemon listens (loopback only),
and where in web/ the pages it serves are."""

HOST, PORT = "127.0.0.1", 8781

# The page, while it moves to Svelte: the old one at /, the new one's build
# at /next/ (web/README.md). Both go once every section is ported.
PAGE_DIR = "legacy"
NEXT_DIR, NEXT_PATH = "dist", "/next"
