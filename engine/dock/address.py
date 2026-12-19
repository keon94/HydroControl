# SPDX-License-Identifier: MIT
"""
engine.dock.address — the dock's Bluetooth address as the owner may pin it:
six pairs of hex digits joined by colons, kept upper-case, as BlueZ writes
it. None (or blank) leaves the link to find the dock itself.
"""

from __future__ import annotations

import re

PATTERN = r"^[0-9A-Fa-f]{2}(:[0-9A-Fa-f]{2}){5}$"
_ADDRESS = re.compile(PATTERN)


class AddressError(ValueError):
    """Not a Bluetooth address."""


def parse(text: str | None) -> str | None:
    """`text` as a pinned address (upper-case), or None for none. Surrounding
    spaces are dropped; anything else that isn't XX:XX:XX:XX:XX:XX raises."""
    if text is None or not text.strip():
        return None
    value = text.strip()
    if not _ADDRESS.match(value):
        raise AddressError(f"{value!r} is not a Bluetooth address (XX:XX:XX:XX:XX:XX, hex digits)")
    return value.upper()
