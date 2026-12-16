# SPDX-License-Identifier: MIT
"""The keyboard package's records."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Lock:
    """A lock key: how to press it, where its LED is, and where the profile
    keeps its default."""
    key_code: int                    # linux/input-event-codes.h: KEY_NUMLOCK
    led: str                         # the LED's suffix: <input>::numlock
    profile_key: str                 # numlock_default
