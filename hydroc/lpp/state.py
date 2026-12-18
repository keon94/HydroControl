# SPDX-License-Identifier: MIT
"""
hydroc.lpp.state — what the dock link keeps between runs: the address it
found the dock at, what the dock advertises as, whether the owner let it
go, and the curves and light it is sent on every connect. A section of the
machine's store, written only by the service's link.
"""

from __future__ import annotations

from hydroc.storage import consts_storage, stores
from hydroc.storage.base import Section

SECTION = "dock"


def open_state() -> Section:
    """The dock's section; read from /etc/hydroc/lpp.json until first written."""
    return stores.open_machine_section(SECTION, legacy=consts_storage.LEGACY_DOCK)
