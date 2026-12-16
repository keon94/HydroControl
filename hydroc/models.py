# SPDX-License-Identifier: MIT
"""The records hydroc/ passes around. Data only: each module that uses one
keeps the table of them and the logic.

(model.py, singular, is the per-model table that migration step 4 retires;
the two Layout records in gpumode.py and nativemode.py go with the G1's code
in steps 4 and 5.)
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Dep:
    """An optional Python dependency, checked the way the service sees it."""
    label: str
    probe: str          # python source; exit 0 = present, prints a detail line
    remedy: str
    optional: bool = True


@dataclass
class Change:
    """One setting an apply changed, or tried to."""
    setting: str
    was: object
    now: object
    ok: bool = True
    error: str = ""

    def __str__(self) -> str:
        arrow = f"{self.was!r} -> {self.now!r}"
        return (f"{self.setting}: {arrow}" if self.ok
                else f"{self.setting}: {arrow} FAILED ({self.error})")


@dataclass(frozen=True)
class Lock:
    """A lock key: how to press it, where its LED is, and where the profile
    keeps its default."""
    key_code: int                    # linux/input-event-codes.h: KEY_NUMLOCK
    led: str                         # the LED's suffix: <input>::numlock
    profile_key: str                 # numlock_default


@dataclass(frozen=True)
class LightbarMode:
    """A chin bar effect, as the ITE 8233 takes it."""
    code: int                        # the effect byte
    source: int                      # the colour source: LB_SOURCE_*
    colour_from: str | None          # "slot", "list", or None: its own colours


@dataclass(frozen=True)
class DisplayMode:
    """A display colour mode and its factory parameters."""
    name: str
    params: dict                     # brightness, red, green, blue, temperature
