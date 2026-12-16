# SPDX-License-Identifier: MIT
"""Eluktronics: the variants' classes (<family>/<variant>.py) and what the
brand makes for them beyond the laptop.

    lpp     the LPP liquid-cooling dock (a family's `dock:` in config/)
"""

from __future__ import annotations

from typing import Mapping


def dock(data: Mapping):
    """The adapter for a family's `dock:`."""
    from vendors.brands.eluktronics import lpp
    return lpp.Lpp(data)


def dock_problems(data: Mapping, where: str) -> list[str]:
    from vendors.brands.eluktronics import lpp
    return lpp.problems(data, where)
