# SPDX-License-Identifier: MIT
"""
desktop.stream.sse — Server-Sent Events, as the daemon sends them
(text/event-stream): read a line at a time, an event ends at a blank line.
"""

from __future__ import annotations

import json


class SseParser:
    """Server-Sent Events, a line at a time: the JSON of each event's data
    once its blank line ends it. Comments (the daemon's keep-alive pings),
    and the fields the daemon doesn't send, are skipped."""

    def __init__(self) -> None:
        self._data: list[str] = []

    def feed(self, line: str) -> dict | None:
        """The event `line` ends, if it ends one with JSON data."""
        if line.startswith("data:"):
            self._data.append(line[len("data:"):].removeprefix(" "))
            return None
        if line or not self._data:
            return None
        raw, self._data = "\n".join(self._data), []
        try:
            event = json.loads(raw)
        except ValueError:
            return None
        return event if isinstance(event, dict) else None
