# SPDX-License-Identifier: MIT
"""
engine.dock.state — what the dock link keeps between runs: the address it
found the dock at, what the dock advertises as, whether the owner let it
go, and the curves and light it is sent on every connect. A section of the
machine's store, written only by the service's link.
"""

from __future__ import annotations

from engine.storage import stores
from engine.storage.base import Section

SECTION = "dock"


def open_state() -> Section:
    """The dock's section of the machine's store."""
    return stores.open_machine_section(SECTION)
