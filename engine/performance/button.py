# SPDX-License-Identifier: MIT
"""
engine.performance.button — the profile button, delivered as an input event.

The chassis's kernel driver turns the profile button into a key on one of
its input devices, which the driver's adapter names (`profile_button()`). On
the machines measured that is the only trace the button leaves: no EC
register changes and no LED moves. Being the thing that listens for it is
what makes the button work at all.

Runs as a daemon thread inside `engine.server`. It reads evdev directly rather
than going through the desktop, so it works on a headless login and does not
care whether anything else has grabbed the key.
"""

from __future__ import annotations

import logging
import os
import struct
import threading

from engine.core import machine
from vendors.compat import override
from vendors.models import InputKey

EVENT_FORMAT = "llHHi"                       # struct input_event
EVENT_SIZE = struct.calcsize(EVENT_FORMAT)
EV_KEY = 0x01
KEY_PRESS = 1

log = logging.getLogger("openchassis.button")


def find_device(name: str) -> str | None:
    """Resolve the evdev node by NAME. event numbers move between boots."""
    try:
        with open("/proc/bus/input/devices") as fh:
            blocks = fh.read().split("\n\n")
    except OSError:
        return None
    for block in blocks:
        if f'Name="{name}"' not in block:
            continue
        for line in block.splitlines():
            if line.startswith("H: Handlers="):
                for tok in line.split("=", 1)[1].split():
                    if tok.startswith("event"):
                        return "/dev/input/" + tok
    return None


class ProfileButton(threading.Thread):
    """Calls `on_press()` every time the profile button is pressed.

    A missing device is not an error worth crashing over -- the button only
    emits its key when the BIOS has it set to performance modes rather than fan
    profiles, and plenty of machines will never see one. The thread reports why
    it is idle through `status()` so the UI can say so instead of silently
    offering a control that cannot work.
    """

    def __init__(self, on_press) -> None:
        super().__init__(daemon=True, name="profile-button")
        self._on_press = on_press
        self._error: str | None = None
        self._path: str | None = None
        self._presses = 0
        self._halt = threading.Event()

    def status(self) -> dict:
        return {"listening": self._path is not None and self._error is None,
                "device": self._path, "error": self._error,
                "presses": self._presses}

    def stop(self) -> None:
        self._halt.set()

    def _idle(self, why: str) -> None:
        self._error = why
        log.warning("not listening: %s", why)

    @override
    def run(self) -> None:
        drv = machine.driver()
        key: InputKey | None = drv.profile_button() if drv is not None else None
        if key is None:
            self._error = "this machine's driver reports no profile button"
            log.info("%s", self._error)
            return
        self._path = find_device(key.device)
        if not self._path:
            self._idle(f'input device "{key.device}" not found -- is '
                       f"{drv.module} loaded?")
            return
        try:
            fh = open(self._path, "rb")
        except OSError as e:
            self._idle(f"{self._path}: {e}")
            return
        log.info("listening on %s (%s)", self._path, key.device)

        with fh:
            while not self._halt.is_set():
                try:
                    data = fh.read(EVENT_SIZE)
                except OSError as e:
                    self._idle(str(e))
                    return
                if not data or len(data) < EVENT_SIZE:
                    self._idle("input device closed")
                    return
                _, _, etype, code, value = struct.unpack(EVENT_FORMAT, data)
                if etype != EV_KEY or code != key.code or value != KEY_PRESS:
                    continue
                self._presses += 1
                log.info("pressed")
                try:
                    self._on_press()
                except Exception as e:
                    # A failed apply must not kill the listener -- the next
                    # press should still work.
                    self._error = f"press handler failed: {e}"
                    log.exception("the press handler failed")
