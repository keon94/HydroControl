# SPDX-License-Identifier: MIT
"""The records engine.dock passes around."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CurvePoint:
    """From `temp_c` up, the dock runs at `value`: a fan percent, or a
    pump mode's name."""
    temp_c: int
    value: int | str


@dataclass(frozen=True)
class Curve:
    """Points, lowest temperature first, and how far the temperature must
    fall below where it was before the curve is read lower."""
    points: tuple[CurvePoint, ...]
    hysteresis_c: int


@dataclass(frozen=True)
class DockCurves:
    """The dock's fan and pump, each following its curve, or None: left to
    the system (what the dock runs at on its own, nothing sent)."""
    fan: Curve | None = None
    pump: Curve | None = None
