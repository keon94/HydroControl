# SPDX-License-Identifier: MIT
"""The support package's records."""

from dataclasses import dataclass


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
    name: str                         # the logger: hydroc.lpp, hydroc.server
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
