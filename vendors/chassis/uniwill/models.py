# SPDX-License-Identifier: MIT
"""The records the Uniwill chassis package passes around: a machine file in
patches/brands/ as parsed, and the driver's hwmon sensors."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DmiMatch:
    field: str                       # the /sys/class/dmi/id name: sys_vendor
    exact: bool                      # DMI_EXACT_MATCH; else a substring
    value: str

    def accepts(self, s: str) -> bool:
        return s == self.value if self.exact else self.value in s


@dataclass(frozen=True)
class MachineFile:
    id: str
    ident: str
    matches: tuple[DmiMatch, ...]
    flags: frozenset[str]            # lower case, prefix dropped: fn_lock


@dataclass(frozen=True)
class Sensor:
    """One hwmon channel the driver creates, and how to read it."""
    id: str                          # what a Reading is called: cpu_temp
    stem: str                        # the hwmon file stem: temp1 -> temp1_input
    unit: str                        # "°C" or "RPM"
    scale: int = 1                   # the raw value divided by this: millidegrees
