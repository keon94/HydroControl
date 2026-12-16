# SPDX-License-Identifier: MIT
"""The performance package's records."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Preset:
    """A named set of power settings, from the variant's defaults."""
    id: str
    label: str
    description: str
    settings: dict = field(default_factory=dict)   # profile key -> value
