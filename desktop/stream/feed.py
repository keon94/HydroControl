# SPDX-License-Identifier: MIT
"""
desktop.stream.feed — the daemon's event stream (/api/events), read on the
GLib main loop.

libsoup 3 opens the stream and a Gio.DataInputStream reads it a line at a
time, each read asynchronous, so the shell is never held up and no thread
is needed. The daemon says when there is something to tell; nothing here
asks on a timer, but for opening the stream again once it broke. libsoup's
typelib comes with WebKitGTK 6, which the app's window needs already.
"""

from __future__ import annotations

import logging
import urllib.parse
from collections.abc import Callable

import gi

gi.require_version("Soup", "3.0")
from gi.repository import Gio, GLib, Soup  # noqa: E402

from desktop.stream.sse import SseParser  # noqa: E402

log = logging.getLogger("openchassis.desktop")

RETRY_MS = 3000                             # the stream broke: how soon, by default, to open it again


class EventFeed:
    """The stream at `url`, kept open: each event to `on_event`, and
    `on_down` when it breaks, and at each try that finds the daemon still
    down: it is opened again `retry_ms` later, until closed."""

    def __init__(self, url: str, *, on_event: Callable[[dict], None],
                 on_down: Callable[[], None], retry_ms: int = RETRY_MS) -> None:
        self._url, self._on_event, self._on_down = url, on_event, on_down
        self._retry_ms = retry_ms
        self._session = Soup.Session()
        self._cancel: Gio.Cancellable | None = None
        self._query: dict[str, str] = {}
        self._retry = 0
        self._up = False

    def open(self, query: dict[str, str]) -> None:
        """The stream for `query`, in place of the one open."""
        self.close()
        self._query = query
        self._connect()

    def close(self) -> None:
        if self._cancel is not None:
            self._cancel.cancel()
            self._cancel = None
        if self._retry:
            GLib.source_remove(self._retry)
            self._retry = 0

    # -- reading -----------------------------------------------------------

    def _connect(self) -> None:
        self._retry = 0
        cancel = self._cancel = Gio.Cancellable()
        url = self._url + ("?" + urllib.parse.urlencode(self._query) if self._query else "")
        msg = Soup.Message.new("GET", url)
        msg.get_request_headers().append("Accept", "text/event-stream")
        self._session.send_async(msg, GLib.PRIORITY_DEFAULT, cancel,
                                 self._opened, (msg, cancel))

    def _opened(self, session: Soup.Session, result: Gio.AsyncResult,
                got: tuple[Soup.Message, Gio.Cancellable]) -> None:
        msg, cancel = got
        try:
            body = session.send_finish(result)
        except GLib.Error as e:
            self._broke(cancel, e.message)
            return
        if msg.get_status() != Soup.Status.OK:
            body.close(None)
            self._broke(cancel, f"HTTP {int(msg.get_status())}")
            return
        self._next(Gio.DataInputStream.new(body), SseParser(), cancel)

    def _next(self, lines: Gio.DataInputStream, parser: SseParser,
              cancel: Gio.Cancellable) -> None:
        lines.read_line_async(GLib.PRIORITY_DEFAULT, cancel, self._line, (parser, cancel))

    def _line(self, lines: Gio.DataInputStream, result: Gio.AsyncResult,
              got: tuple[SseParser, Gio.Cancellable]) -> None:
        parser, cancel = got
        try:
            line, _length = lines.read_line_finish_utf8(result)
        except GLib.Error as e:
            self._broke(cancel, e.message)
            return
        if line is None:
            self._broke(cancel, "the daemon ended the stream")
            return
        event = parser.feed(line.rstrip("\r"))
        if event is not None:
            self._up = True
            self._on_event(event)
        self._next(lines, parser, cancel)

    def _broke(self, cancel: Gio.Cancellable, why: str) -> None:
        """Told that the daemon is gone; then the stream again, later. A
        stream closed on purpose (cancelled) is neither."""
        if cancel.is_cancelled():
            return
        if self._up:
            log.info("the daemon's stream broke: %s", why)
        self._up = False
        self._on_down()
        self._retry = GLib.timeout_add(self._retry_ms, self._again)

    def _again(self) -> bool:
        self._connect()
        return False
