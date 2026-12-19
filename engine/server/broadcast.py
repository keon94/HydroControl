# SPDX-License-Identifier: MIT
"""
engine.server.broadcast — what the daemon tells its clients unasked.

Every client (the page, the tray, a widget) opens one stream, /api/events,
and is told:

  * the readings, once a sample, at the interval picked in Settings
    (POST /api/monitoring): the daemon times them, no client does;
  * the figures it opened the stream for, with them;
  * which parts of the machine changed, and why: a request that changed
    something, a mark in the readings (a preset put in force by the
    button, the dock connecting, the machine unplugged), or what the
    hardware holds and the health checks, looked at every SETTINGS_CHECK_S.

The machine is read only while someone listens: with no stream open there
is no sampling task, as there were no reads when no window asked.
Reads run on a worker thread, never on the event loop; a client that stops
reading loses its oldest events, never holds up the others.
"""

from __future__ import annotations

import asyncio
import dataclasses
import logging
import time
from typing import TYPE_CHECKING

from engine.server import feed
from engine.server.models.events import (TOPICS, ChangedEvent, StatsEvent, StreamEvent,
                                         TelemetryEvent, Topic)

if TYPE_CHECKING:
    from engine.server.daemon import Daemon

log = logging.getLogger("openchassis.server")

# What a client that stops reading may fall behind by, in events.
BACKLOG = 32
# How often what the hardware holds and the health checks are looked at for
# a change nobody asked the daemon for (a key on the keyboard).
SETTINGS_CHECK_S = 10.0


@dataclasses.dataclass(frozen=True)
class Wants:
    """What a stream was opened for: the readings (with the GPU's), and
    the figures named in `stats` (None: none; "": all)."""

    telemetry: bool = True
    gpu: bool = False
    stats: str | None = None


class Listener:
    """One open stream: what it wants, and its events not yet sent."""

    def __init__(self, wants: Wants) -> None:
        self.wants = wants
        self._events: asyncio.Queue[StreamEvent] = asyncio.Queue(BACKLOG)

    def put(self, event: StreamEvent | None) -> None:
        """Queue an event (None: the end), dropping the oldest when the
        client is behind. On the event loop only."""
        if self._events.full():
            self._events.get_nowait()
        self._events.put_nowait(event)

    async def next(self) -> StreamEvent | None:
        """The next event to send; None once the stream is to end."""
        return await self._events.get()


class Broadcaster:
    """The open streams of one daemon, and the task that samples for them."""

    def __init__(self, daemon: Daemon, *, check_every_s: float = SETTINGS_CHECK_S) -> None:
        self._d = daemon
        self._check_every_s = check_every_s
        self._listeners: list[Listener] = []
        self._loop: asyncio.AbstractEventLoop | None = None
        self._task: asyncio.Task | None = None

    def listen(self, wants: Wants) -> Listener:
        """A new stream, told first that everything changed (it has nothing
        yet). Starts the sampling if it's the first. On the event loop."""
        listener = Listener(wants)
        listener.put(ChangedEvent(topics=list(TOPICS), cause="connected"))
        self._listeners.append(listener)
        self._loop = asyncio.get_running_loop()
        if self._task is None or self._task.done():
            self._task = self._loop.create_task(self._sample())
        return listener

    def leave(self, listener: Listener) -> None:
        """A stream closed. The sampling stops at its next turn if it was
        the last."""
        if listener in self._listeners:
            self._listeners.remove(listener)

    def close(self) -> None:
        """End every stream: the server is stopping, and would otherwise
        wait for them. On the event loop."""
        for listener in self._listeners:
            listener.put(None)
        self._listeners.clear()

    @property
    def listening(self) -> int:
        return len(self._listeners)

    def publish(self, topics: list[Topic], cause: str) -> None:
        """Tell every stream these parts changed. From any thread."""
        loop = self._loop
        if loop is None or not self._listeners or not topics:
            return
        event = ChangedEvent(topics=topics, cause=cause)
        try:
            loop.call_soon_threadsafe(self._tell_all, event)
        except RuntimeError:                    # the loop has closed
            pass

    def _tell_all(self, event: StreamEvent) -> None:
        for listener in list(self._listeners):
            listener.put(event)

    async def _sample(self) -> None:
        """Read and tell, once an interval, while anyone listens."""
        was: dict | None = None
        settings: str | None = None
        checked = time.monotonic()
        while self._listeners:
            began = time.monotonic()
            look = began - checked >= self._check_every_s
            try:
                told, was, now = await asyncio.to_thread(
                    self._read, list(self._listeners), was, settings, look)
            except Exception:                   # noqa: BLE001 -- keep sampling
                log.exception("event stream: a sample failed")
                told, now = [], None
            if now is not None:
                settings, checked = now, began
            for listener, event in told:
                listener.put(event)
            await asyncio.sleep(max(0.05, self._interval_s() - (time.monotonic() - began)))
        self._task = None

    def _interval_s(self) -> float:
        try:
            return feed.interval_ms(self._d) / 1000
        except Exception:                       # noqa: BLE001 -- the profile can't be read
            return 1.0

    def _read(self, listeners: list[Listener], was: dict | None, settings: str | None,
              look: bool) -> tuple[list, dict, str | None]:
        """One sample for `listeners`, on a worker thread: each one's
        events, the readings' marks, and the settings' digest when it was
        looked at (`look`, or there is none yet), compared with `settings`."""
        d = self._d
        gpu = any(lst.wants.gpu or feed.needs_gpu(lst.wants.stats) for lst in listeners)
        readings = d.readings(gpu=gpu)
        tel = feed.telemetry(d, readings)
        topics = feed.changed_marks(was, tel)
        now = None
        if look or settings is None:
            now = feed.settings_print(d)
            if settings is not None and now != settings and "system" not in topics:
                topics.append("system")
        told: list[tuple[Listener, StreamEvent]] = []
        for listener in listeners:
            if topics:
                told.append((listener, ChangedEvent(topics=topics, cause="read")))
            if listener.wants.telemetry:
                told.append((listener, TelemetryEvent(telemetry=tel)))
            if listener.wants.stats is not None:
                told.append((listener, StatsEvent(
                    stats=feed.figures(d, listener.wants.stats, readings))))
        return told, feed.marks(tel), now
