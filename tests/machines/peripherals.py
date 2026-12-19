# SPDX-License-Identifier: MIT
"""A variant's peripherals as config/ describes them, for tests.

The engine reads keyboard layouts, white balance, the light bar and the dock
through machine.peripherals(); a test pins that to a machine in config/
instead of whatever this computer's DMI says.
"""

from __future__ import annotations

from unittest import mock

from vendors import loader
from vendors.models import Peripherals
from tests.machines.fake_machine import G2_KEY

G2 = G2_KEY


def of(key: str = G2) -> Peripherals:
    config = loader.load()
    v = config.variants[key]
    return loader.peripherals(v, config.chassis[v.chassis])


def pinned(p: Peripherals | None = None):
    """Patch machine.peripherals() to return `p` (the G2's by default)."""
    from engine.core import machine
    return mock.patch.object(machine, "peripherals",
                             return_value=of() if p is None else p)
