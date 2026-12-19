# SPDX-License-Identifier: MIT
"""The support package's records."""

from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Dep:
    """An optional Python dependency, checked the way the service sees it."""
    label: str
    probe: str          # python source; exit 0 = present, prints a detail line
    remedy: str
    optional: bool = True


@dataclass(frozen=True)
class BtDevice:
    """A Bluetooth device BlueZ knows: paired, seen, or connected."""
    address: str
    name: str
    connected: bool


@dataclass(frozen=True)
class LogLine:
    """One log record as the app shows it: numbered in order of arrival,
    so a client can ask for what came after the last one it has."""
    seq: int
    t: float                          # seconds since the epoch
    level: str                        # INFO, WARNING, ...
    name: str                         # the logger: openchassis.dock, openchassis.server
    msg: str                          # the message, a traceback's lines included



@dataclass(frozen=True)
class MonitorBounds:
    """The intervals between reads of one source that can be picked, in
    milliseconds (config/app.yaml's monitoring.<source>), and the one in
    force until one is."""
    min_ms: int
    max_ms: int
    default_ms: int

    def holds(self, ms) -> bool:
        """Whether `ms` is an interval that can be picked."""
        return isinstance(ms, int) and not isinstance(ms, bool) and self.min_ms <= ms <= self.max_ms


@dataclass(frozen=True)
class Figures:
    """What the statistics are read from, at one moment: the telemetry, the
    dock as the service last set it, and the charge charging stops at."""
    tel: dict
    dock: dict = field(default_factory=dict)
    charge_stop: int = 100


@dataclass(frozen=True)
class Stat:
    """One figure a client can show (engine/support/stats.py): its section,
    its label, how it reads, and what it needs read beyond the EC and the
    kernel ("gpu": the GPU's own figures; "dock": the cooler's status).
    `head`, where given, is the label at the moment, for one that changes."""
    id: str
    group: str
    label: str
    text: Callable[[Figures], str]
    why: str = ""
    needs: str = ""
    head: Callable[[Figures], str] | None = None

    def row(self, f: Figures) -> dict:
        """The figure as shown now."""
        return {"id": self.id, "group": self.group, "text": self.text(f),
                "label": self.head(f) if self.head else self.label, "why": self.why}

    def describe(self) -> dict:
        """The figure as offered, for a client to list and pick from."""
        return {"id": self.id, "group": self.group, "label": self.label,
                "why": self.why, "needs": self.needs}
