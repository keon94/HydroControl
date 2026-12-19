# SPDX-License-Identifier: MIT
"""
desktop.tray.client — the daemon's HTTP API, as the tray uses it: the figures,
their catalogue, the presets, and putting one in force. Reads are open; a
POST carries the token the daemon hands whoever is at the keyboard
(engine/security/apitoken.py), read afresh each time, as it changes when
the daemon restarts.
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

from engine.security import apitoken
from desktop.consts_shell import URL
from desktop.tray.models import Timeouts

log = logging.getLogger("openchassis.tray")

class DaemonClient:
    """One request at a time to the daemon at `url`; None when it can't be
    reached or answers with no JSON. A write with no answer in time is
    {"ok": None}: it may yet be done."""

    def __init__(self, url: str = URL, timeouts: Timeouts = Timeouts()) -> None:
        self._url, self._timeouts = url.rstrip("/"), timeouts

    def get(self, path: str) -> dict | None:
        return self._send(urllib.request.Request(self._url + path), self._timeouts.read,
                          late=None)

    def post(self, path: str, body: dict) -> dict | None:
        req = urllib.request.Request(
            self._url + path, data=json.dumps(body).encode(), method="POST",
            headers={"Content-Type": "application/json",
                     apitoken.HEADER: apitoken.read_token() or ""})
        return self._send(req, self._timeouts.write,
                          late={"ok": None, "error": f"no answer in {self._timeouts.write:g} s"})

    @staticmethod
    def _send(req: urllib.request.Request, timeout: float, *, late: dict | None) -> dict | None:
        """The answer's JSON; `late` if none came in `timeout`; None if the
        daemon can't be reached or its answer isn't JSON."""
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            try:
                return json.load(e)                    # the daemon's reason, e.g. a refusal
            except ValueError:
                return {"ok": False, "error": f"HTTP {e.code}"}
        except (TimeoutError, urllib.error.URLError) as e:
            if isinstance(e, TimeoutError) or isinstance(e.reason, TimeoutError):
                return late
            return None
        except (OSError, ValueError):
            return None
