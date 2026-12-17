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
