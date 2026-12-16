# SPDX-License-Identifier: MIT
"""The components' records."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LightbarMode:
    """A light bar effect, as the ITE 8233 takes it."""
    code: int                        # the effect byte
    source: int                      # the colour source: SOURCE_*
    colour_from: str | None          # "slot", "list", or None: its own colours
