# SPDX-License-Identifier: MIT
"""The records the Uniwill chassis package passes around: a machine file in
patches/brands/ as parsed, the driver's hwmon sensors, and the fan tables."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from vendors.models import FanPoint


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
    unit: str                        # "°C", "RPM" or "PWM"
    scale: int = 1                   # the raw value divided by this: millidegrees
    file: str = ""                   # the file, when it isn't <stem>_input: pwm1

    @property
    def path(self) -> str:
        return self.file or f"{self.stem}_input"


@dataclass(frozen=True)
class FanTable:
    """One fan's table as the EC stores it, each part its own register."""
    up: bytes                        # °C each point starts at; 0xFF unused
    down: bytes                      # °C it falls back below
    duty: bytes                      # of FanTableConfig.duty_full

    def parts(self) -> dict[str, bytes]:
        return {"up": self.up, "down": self.down, "duty": self.duty}


def _curves(named: Mapping) -> dict[str, dict[str, tuple[FanPoint, ...]]]:
    return {name: {fan: tuple(FanPoint(*p) for p in pts) for fan, pts in by_fan.items()}
            for name, by_fan in named.items()}


@dataclass(frozen=True)
class FanTableConfig:
    """A variant's `fan_curve:` block (config/schema/chassis/uniwill.yaml)."""
    fans: tuple[str, ...]
    switch: str                      # "edge" or "plain"
    latch_register: str | None       # None where the tables need no latch
    latch_field: str | None
    duty_full: int
    settle_s: float
    min_points: int
    max_points: int
    min_duty: int
    max_temp_c: int
    note: str
    presets: Mapping[str, Mapping[str, tuple[FanPoint, ...]]]
    mode_tables: Mapping[str, Mapping[str, tuple[FanPoint, ...]]]

    @classmethod
    def from_data(cls, d: Mapping) -> FanTableConfig:
        latch = d.get("latch", {})
        return cls(
            fans=tuple(d["fans"]), switch=d["switch"],
            latch_register=latch.get("register"), latch_field=latch.get("field"),
            duty_full=d["duty_full"], settle_s=d["settle_ms"] / 1000,
            min_points=d["min_points"], max_points=d["max_points"],
            min_duty=d["min_duty"], max_temp_c=d["max_temp_c"],
            note=d.get("note", "").strip(),
            presets=_curves(d.get("presets", {})),
            mode_tables=_curves(d.get("mode_tables", {})))
