# SPDX-License-Identifier: MIT
"""
engine.server.routes.logstream — the daemon's log, as it's written.

Server-Sent Events: the lines kept after `?after=<run>-<seq>` (or the
Last-Event-ID a reconnecting EventSource sends), then each new one as it's
logged, until the client goes. A comment line every LOG_KEEPALIVE_S keeps
an idle stream open and notices a client that left.

Guarded like a POST (engine.server.guard). The token comes in its header,
so the app reads this with fetch() rather than EventSource, which could
only put it in the URL, and so in the request log.
"""

from __future__ import annotations

import asyncio
import dataclasses
from collections.abc import AsyncIterator

from fastapi import Request
from fastapi.responses import StreamingResponse

from engine.server.models.base import ApiModel
from engine.server.routing import router
from engine.support import logs
from engine.support.models import LogLine

LOG_KEEPALIVE_S = 15.0

routes = router("logstream")


class LogEvent(ApiModel):
    """An event's data: one log line, numbered in order of arrival within
    its run (the daemon's start); the event's id is "<run>-<seq>"."""

    seq: int
    t: float
    level: str
    name: str
    msg: str
    run: str


class EventStream(StreamingResponse):
    """Server-Sent Events, each a LogEvent as its data."""

    media_type = "text/event-stream"


def sse(line: LogLine) -> bytes:
    """One log line as a Server-Sent Event, "<run>-<seq>" its id."""
    data = LogEvent(**dataclasses.asdict(line), run=logs.RUN).model_dump_json()
    return f"id: {logs.RUN}-{line.seq}\ndata: {data}\n\n".encode()


def resume_after(asked: str) -> int:
    """The seq to stream after, from "<run>-<seq>": 0 when nothing is asked,
    or it's another run's (the daemon restarted since)."""
    run, _, seq = asked.rpartition("-")
    if run != logs.RUN:
        return 0
    try:
        return max(0, int(seq))
    except ValueError:
        return 0


class _Listener:
    """A log listener on the event loop: lines logged on any thread are
    handed to the loop, and dropped once `backlog` of them wait unread, so
    the log never waits for a client."""

    def __init__(self, loop: asyncio.AbstractEventLoop, backlog: int) -> None:
        self._loop = loop
        self.lines: asyncio.Queue[LogLine] = asyncio.Queue(backlog)

    def put_nowait(self, line: LogLine) -> None:
        try:
            self._loop.call_soon_threadsafe(self._put, line)
        except RuntimeError:                    # the loop has closed
            pass

    def _put(self, line: LogLine) -> None:
        if not self.lines.full():
            self.lines.put_nowait(line)


async def _lines(after: int, keepalive: float) -> AsyncIterator[bytes]:
    """The kept lines after `after`, then each new one as it comes, waited
    for on the loop itself, so a stop never waits on a stream."""
    listener = _Listener(asyncio.get_running_loop(), logs.LISTENER_BACKLOG)
    kept, _ = logs.recent.subscribe(after, listener=listener)
    try:
        for line in kept:
            yield sse(line)
        while True:
            try:
                yield sse(await asyncio.wait_for(listener.lines.get(), keepalive))
            except TimeoutError:
                yield b": keepalive\n\n"
    finally:
        logs.recent.unsubscribe(listener)


@routes.get("/api/logs/stream", response_class=EventStream,
            responses={200: {"model": LogEvent, "description": "Server-Sent Events, "
                             "each a LogEvent as its data"}})
def stream(request: Request, after: str = "") -> EventStream:
    asked = request.headers.get("last-event-id") or after
    return EventStream(_lines(resume_after(asked), LOG_KEEPALIVE_S))
