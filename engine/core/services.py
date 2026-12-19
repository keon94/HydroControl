# SPDX-License-Identifier: MIT
"""
engine.core.services — the services this one process runs.

OpenChassis is one root process. Each thing it does on its own — hand the
app its token, apply the saved settings at boot and after sleep, hold the
cooling dock's link, watch the kernel — is a Service: started in order,
stopped in reverse, each with its own state to report. They're separate
in the code, not in systemd: one that fails to start is logged and
reported, and the others run without it.

    services = Services()
    services.add(Simple("tokens", keeper.start, keeper.stop), dock, ...)
    services.start()
    ...
    services.stop()

A service that subscribes to the events hub is added before the hub, so
its subscriptions are in place when the hub first reads.
"""

from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from collections.abc import Callable, Collection

from engine.core.models import ServiceState

log = logging.getLogger("openchassis.services")


class Service(ABC):
    """One thing the process does. `start` must not block: a service with
    work of its own runs it on its own thread, or the hub's."""

    name: str = ""

    @abstractmethod
    def start(self) -> None:
        ...

    def stop(self) -> None:
        """Undo start, quickly: the process is ending."""

    def status(self) -> dict:
        """What it's doing, for the app."""
        return {}


class Simple(Service):
    """A service made of functions, for what already has its own start."""

    def __init__(self, name: str, start: Callable[[], None],
                 stop: Callable[[], None] | None = None,
                 status: Callable[[], dict] | None = None) -> None:
        self.name = name
        self._start, self._stop, self._status = start, stop, status

    def start(self) -> None:
        self._start()

    def stop(self) -> None:
        if self._stop is not None:
            self._stop()

    def status(self) -> dict:
        return self._status() if self._status is not None else {}


class Services:
    """The process's services, in the order they start."""

    def __init__(self) -> None:
        self._all: list[Service] = []
        self._state: dict[str, ServiceState] = {}

    def add(self, *services: Service) -> None:
        for s in services:
            if s.name in self._state:
                raise ValueError(f"two services named {s.name!r}")
            self._all.append(s)
            self._state[s.name] = ServiceState()

    def get(self, name: str) -> Service | None:
        return next((s for s in self._all if s.name == name), None)

    def start(self, names: Collection[str] | None = None) -> None:
        """Start those not running yet, in order: all, or only `names`."""
        for s in self._all:
            st = self._state[s.name]
            if st.running or (names is not None and s.name not in names):
                continue
            try:
                s.start()
            except Exception as e:                       # noqa: BLE001
                st.error = str(e) or type(e).__name__
                log.exception("service %s: didn't start: %s", s.name, st.error)
                continue
            st.running, st.since = True, time.time()
            log.info("service %s: started", s.name)

    def stop(self) -> None:
        for s in reversed(self._all):
            st = self._state[s.name]
            if not st.running:
                continue
            try:
                s.stop()
            except Exception as e:                       # noqa: BLE001
                log.exception("service %s: didn't stop cleanly: %s", s.name, e)
            st.running = False
            log.info("service %s: stopped", s.name)

    def status(self) -> dict:
        out = {}
        for s in self._all:
            st = self._state[s.name]
            try:
                extra = s.status() if st.running else {}
            except Exception as e:                       # noqa: BLE001
                extra = {"status_error": str(e)}
            out[s.name] = {"running": st.running, "since": st.since,
                           "error": st.error, **extra}
        return out
