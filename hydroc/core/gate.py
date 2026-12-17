# SPDX-License-Identifier: MIT
"""
hydroc.core.gate -- nothing runs until the machine is one config/ supports,
on firmware its data was measured on or the owner accepted.

The server always answers the app, so the app can say what's wrong. What
it does on its own (the services: settings put back at boot, the fan
curves read, the dock, the button) waits behind the gate, and every write
is refused while it's shut. Three states:

- "open": a supported machine on measured firmware, or firmware the owner
  accepted. The services start.
- "ask": a supported machine on firmware a part of its data wasn't measured
  on (the EC's, the BIOS's or both). The app asks: Ignore (accepted for
  good, for these versions of this machine), Ignore Once (until the service
  restarts) or Exit (the service stays held).
- "unsupported": no variant in config/ matches, or it's refused. The app
  says so and closes.
- "unchecked": something kept it from deciding (config/ or a class is
  broken, or the chassis couldn't be read to confirm a DMI match). The app
  says what, and can try again.

The last two are decided again whenever the app asks, since the machine
can be unreadable for a moment at boot.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
import threading
from collections.abc import Callable

from hydroc.core.consts_paths import ACCEPTED_FIRMWARE_PATH
from hydroc.core.models import FirmwareAsk
from vendors.models import PARTS, Detected

log = logging.getLogger("hydroc.gate")

OPEN, ASK, UNSUPPORTED, UNCHECKED = "open", "ask", "unsupported", "unchecked"
IGNORE, IGNORE_ONCE, EXIT = "ignore", "ignore-once", "exit"


class FirmwareGate:
    """Holds the service's own work until the machine and its firmware are
    settled (the module docstring has the states)."""

    def __init__(self, detect: Callable[[], Detected], *,
                 path: str = ACCEPTED_FIRMWARE_PATH) -> None:
        self._detect = detect
        self._path = path
        self._lock = threading.Lock()
        self._state: str | None = None
        self._ask: FirmwareAsk | None = None
        self._why = ""
        self._waiting: list[Callable[[], None]] = []

    @property
    def held(self) -> bool:
        return self._state != OPEN

    def start(self, on_open: Callable[[], None]) -> None:
        """Decide, and call `on_open` now if the gate is open, else once
        the owner's answer opens it."""
        with self._lock:
            self._waiting.append(on_open)
        self._decide()

    def status(self) -> dict:
        """For the app: the state, and what to ask or why it's unsupported."""
        if self._state in (UNSUPPORTED, UNCHECKED):
            self._decide()
        return {"state": self._state, "why": self._why,
                "ask": self._ask.to_dict() if self._ask else None}

    def answer(self, choice: str) -> dict:
        """The owner's answer to "ask"."""
        if self._state != ASK or self._ask is None:
            return {"ok": False, "error": f"nothing to answer: the gate is {self._state}"}
        ask = self._ask
        if choice == EXIT:
            log.warning("firmware: the owner chose Exit; the service stays held (%s)", ask.note)
            return {"ok": True, "state": self._state}
        if choice not in (IGNORE, IGNORE_ONCE):
            return {"ok": False, "error": f"unknown choice {choice!r}"}
        if choice == IGNORE:
            self._accept(ask)
        log.warning("firmware: the owner chose %s on %s, %s: %s",
                    "Ignore" if choice == IGNORE else "Ignore Once", ask.name,
                    ", ".join(f"{p.upper()} {v}" for p, v in ask.running.items()), ask.note)
        self._open()
        return {"ok": True, "state": self._state}

    # -- deciding -------------------------------------------------------

    def _decide(self) -> None:
        d = self._detect()
        if d.machine is None:
            with self._lock:
                self._state = UNSUPPORTED if d.checked else UNCHECKED
                self._ask = None
                self._why = f"{d.why}: {d.error}" if d.error else d.why
            return
        ask = self._question(d)
        if ask is None or self._accepted(ask):
            self._open()
            return
        with self._lock:
            self._state, self._ask, self._why = ASK, ask, ask.note
        log.warning("firmware: held until the owner answers: %s", ask.note)

    @staticmethod
    def _question(d: Detected) -> FirmwareAsk | None:
        """What to ask about the firmware, or None if all of it was measured."""
        fw = d.machine.firmware
        off = [p for p in PARTS if getattr(fw, p) == "unverified"]
        if not off:
            return None
        running = {p: fw.running.part(p) if fw.running else None for p in off}
        v = d.variant                                # None only when a test pins one
        measured = {p: str(v.versions(p)) for p in off} if v else {}
        return FirmwareAsk(variant=v.key if v else d.machine.name, name=d.machine.name,
                           running=running, measured=measured, note=fw.note or "")

    def _open(self) -> None:
        with self._lock:
            if self._state == OPEN:
                return
            self._state, self._ask, self._why = OPEN, None, ""
            waiting, self._waiting = self._waiting, []
        for on_open in waiting:
            on_open()

    # -- what the owner accepted ----------------------------------------

    def _read(self) -> dict:
        try:
            with open(self._path, encoding="utf-8") as fh:
                saved = json.load(fh)
            return saved if isinstance(saved, dict) else {}
        except (OSError, ValueError):
            return {}

    def _accepted(self, ask: FirmwareAsk) -> bool:
        mine = self._read().get(ask.variant, {})
        return all(v in mine.get(p, []) for p, v in ask.running.items())

    def _accept(self, ask: FirmwareAsk) -> None:
        """Keep the versions as accepted, written whole or not at all."""
        saved = self._read()
        mine = saved.setdefault(ask.variant, {})
        for p, v in ask.running.items():
            if v not in mine.setdefault(p, []):
                mine[p].append(v)
        try:
            os.makedirs(os.path.dirname(self._path), exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self._path))
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(saved, fh, indent=2)
            os.replace(tmp, self._path)
        except OSError as e:
            log.error("firmware: couldn't keep the answer in %s (%s); "
                      "it holds until the service restarts", self._path, e)
