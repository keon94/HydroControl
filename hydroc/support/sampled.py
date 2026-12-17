# SPDX-License-Identifier: MIT
"""
hydroc.support.sampled — one reading shared by every client.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from typing import Generic, TypeVar

T = TypeVar("T")


class Sampled(Generic[T]):
    """One reading shared by every client, taken at most once per `max_age`.

    Each /api/telemetry used to read the EC itself, so EC traffic grew with
    the number of clients: the window, a shell widget, a script. Sustained
    EC traffic is the one load this project has seen stop the fans (the
    chassis notes in vendors/chassis/). Concurrent requests wait for the one
    read in flight rather than starting their own, and nobody asking means
    no reads at all.
    """

    def __init__(self, read: Callable[[], T], max_age: float = 0.9,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._read = read
        self._max_age = max_age
        self._clock = clock
        self._lock = threading.Lock()
        self._value: T | None = None
        self._at: float | None = None

    def set_max_age(self, seconds: float) -> None:
        """Serve a reading for up to `seconds` from now on."""
        with self._lock:
            self._max_age = seconds

    def get(self) -> T | None:
        """The reading, taken now if the last is older than `max_age`."""
        with self._lock:
            now = self._clock()
            if self._at is None or now - self._at >= self._max_age:
                self._value = self._read()
                self._at = self._clock()
            return self._value
