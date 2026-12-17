# SPDX-License-Identifier: MIT
"""
hydroc.performance.fanstate — whether the fan curves can be read right now.

The curves live in the machine. Reading them the first time can take a
second or more, and writing them several. A request must not wait on that,
so while either is under way the curves are left out of what's read, and
the app says what's happening instead of hanging.

The server reads them on the events hub's worker at start and on waking,
ahead of the saved settings being put back; until then they're "reading".
Every change of phase moves `seq`, which /api/telemetry carries, so an
open window fetches the curves again when, and only when, there's
something new to see.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from hydroc.core.events import Hub

log = logging.getLogger("hydroc.fans")

READING, WRITING = "reading", "writing"


class FanState:
    """The fan curves' phase: None (readable now), reading or writing."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._reads = 0
        self._writes = 0
        self.seq = 0

    @property
    def phase(self) -> str | None:
        with self._lock:
            return WRITING if self._writes else READING if self._reads else None

    def readable(self) -> bool:
        """Whether the curves can be read without waiting on a read or a write."""
        return self.phase is None

    def watch(self, hub: Hub, read: Callable[[], object]) -> None:
        """Read the curves (`read`) on `hub`'s worker at start and on waking.
        Until the first read they're "reading"."""
        self._move(reads=1)
        hub.on_start(lambda: self._read(read, held=True))
        hub.on_resume(lambda: self._read(read, held=False))

    @contextmanager
    def writing(self) -> Iterator[None]:
        """Around a write of the curves, or their release."""
        self._move(writes=1)
        try:
            yield
        finally:
            self._move(writes=-1)

    def _read(self, read: Callable[[], object], *, held: bool) -> None:
        """Read once; `held`: watch() already counted this read in."""
        if not held:
            self._move(reads=1)
        try:
            read()
        except Exception as e:                          # noqa: BLE001
            log.warning("fans: the curves couldn't be read: %s", e)
        finally:
            self._move(reads=-1)

    def _move(self, *, reads: int = 0, writes: int = 0) -> None:
        with self._lock:
            self._reads += reads
            self._writes += writes
            self.seq += 1
