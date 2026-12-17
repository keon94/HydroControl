# SPDX-License-Identifier: MIT
"""
ui.tray.client — the daemon's HTTP API, as the tray uses it: the figures,
their catalogue, the presets, and putting one in force. Reads are open; a
POST carries the token the daemon hands whoever is at the keyboard
(hydroc/security/apitoken.py), read afresh each time, as it changes when
the daemon restarts.
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

from hydroc.security import apitoken
from ui.consts_shell import URL

log = logging.getLogger("hydroc.tray")

TIMEOUT_S = 3.0


class DaemonClient:
    """One request at a time to the daemon at `url`; None when it can't be
    reached or answers with no JSON."""

    def __init__(self, url: str = URL) -> None:
        self._url = url.rstrip("/")

    def get(self, path: str) -> dict | None:
        return self._send(urllib.request.Request(self._url + path))

    def post(self, path: str, body: dict) -> dict | None:
        req = urllib.request.Request(
            self._url + path, data=json.dumps(body).encode(), method="POST",
            headers={"Content-Type": "application/json",
                     apitoken.HEADER: apitoken.read_token() or ""})
        return self._send(req)

    @staticmethod
    def _send(req: urllib.request.Request) -> dict | None:
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            try:
                return json.load(e)                    # the daemon's reason, e.g. a refusal
            except ValueError:
                return {"ok": False, "error": f"HTTP {e.code}"}
        except (OSError, ValueError):
            return None
