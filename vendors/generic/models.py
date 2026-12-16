# SPDX-License-Identifier: MIT
"""The records vendors/generic passes around."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Variable:
    """A UEFI variable's contents: the attributes, then the data."""
    attrs: int
    data: bytes


@dataclass(frozen=True)
class VariableByte:
    """One byte kept in a UEFI variable, and the size the variable was
    measured at, so a different structure is refused rather than written."""
    name: str                        # the efivarfs file name: <Name>-<GUID>
    offset: int                      # into the data, past the attributes
    size: int                        # the data's length, as measured
