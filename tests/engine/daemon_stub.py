# SPDX-License-Identifier: MIT
"""A Daemon for tests: an in-memory profile, a gate that's open (or held),
the stand-in hardware a test gives it, and a client that talks to it as
the app does, in process or over a real socket."""

from __future__ import annotations

import threading
import unittest
from collections.abc import Callable

import uvicorn
from fastapi.testclient import TestClient

from hydroc.lpp.events import AIR
from hydroc.security import apitoken
from hydroc.server.app import create_app
from hydroc.server.daemon import Daemon
from hydroc.server.main import bind

BASE = "http://127.0.0.1:8781"


class MemoryProfile:
    """The saved profile, in memory: `profile` is what's saved. A test may
    swap `load` for one that raises (an unreadable profile)."""

    def __init__(self, profile: dict | None = None) -> None:
        self.profile = dict(profile or {})
        self.saves = 0

    def load(self) -> tuple[dict, str | None]:
        return dict(self.profile), "memory"

    def save(self, profile: dict) -> str:
        self.profile = dict(profile)
        self.saves += 1
        return "memory"

    def update(self, change) -> str:
        return self.save(change(dict(self.profile)))

    def adopt_legacy(self) -> bool:
        return False

    where = "memory"


class Gate:
    """The firmware gate: open unless `held`."""

    def __init__(self, held: bool = False) -> None:
        self.held = held
        self.answers: list[str] = []

    def status(self) -> dict:
        return {"state": "held" if self.held else "open"}

    def answer(self, choice: str) -> dict:
        self.answers.append(choice)
        self.held = False
        return {"ok": True}

    def start(self, on_open: Callable[[], None]) -> None:
        if not self.held:
            on_open()


def make_daemon(*, hw=None, profile: dict | None = None, held: bool = False,
                cooling: str = AIR.id, kinds: list | None = None, **kw) -> Daemon:
    """A Daemon over `hw` (else the real Hardware class, which the stand-in
    machine of tests.engine.stub_machine drives), with `profile` saved."""
    return Daemon(hw=hw, profiles=MemoryProfile(profile), gate=Gate(held),
                  cooling=lambda: cooling, kinds=lambda: kinds or [AIR], **kw)


def client(daemon: Daemon, *, token: bool = True) -> TestClient:
    """A client as the app is one: from the daemon's own origin, with its
    token unless told otherwise."""
    headers = {apitoken.HEADER: daemon.tokens.token} if token else {}
    return TestClient(create_app(daemon), base_url=BASE, headers=headers)


def serve(case: unittest.TestCase, daemon: Daemon) -> int:
    """The daemon's app on a real socket, on a port of its own, until the
    test ends; the port."""
    port, stop = start(daemon)
    case.addCleanup(stop)
    return port


def start(daemon: Daemon) -> tuple[int, Callable[[], None]]:
    """The daemon's app on a real socket: the port, and what stops it."""
    sock = bind("127.0.0.1", 0)
    server = uvicorn.Server(uvicorn.Config(create_app(daemon), log_config=None,
                                           access_log=False, timeout_graceful_shutdown=1))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()

    def stop() -> None:
        server.should_exit = True
        thread.join(5)
        sock.close()

    while not server.started and thread.is_alive():
        threading.Event().wait(0.01)
    return sock.getsockname()[1], stop
