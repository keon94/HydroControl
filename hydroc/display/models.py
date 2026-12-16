# SPDX-License-Identifier: MIT
"""The display package's records."""

from dataclasses import dataclass


@dataclass(frozen=True)
class DisplayMode:
    """A display colour mode and its factory parameters."""
    name: str
    params: dict                     # brightness, red, green, blue, temperature
