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
