# SPDX-License-Identifier: MIT
"""engine.server.consts_server — where the daemon listens (loopback only),
and where in web/ the pages it serves are."""

HOST, PORT = "127.0.0.1", 8781

# The page: web/'s Svelte build, served at / (web/README.md).
PAGE_DIR = "dist"
