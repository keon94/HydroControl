# SPDX-License-Identifier: MIT
"""The lighting package's records."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LightbarMode:
    """A chin bar effect, as the ITE 8233 takes it."""
    code: int                        # the effect byte
    source: int                      # the colour source: LB_SOURCE_*
    colour_from: str | None          # "slot", "list", or None: its own colours
