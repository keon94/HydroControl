# SPDX-License-Identifier: MIT
"""
hydroc.server.routes.fans — the machine's fan curves and named fan profiles.
"""

from __future__ import annotations

from typing import Literal

from hydroc.server.deps import DaemonDep, Payload, reply
from hydroc.server.routing import router

routes = router()


@routes.get("/api/fan")
def fans(d: DaemonDep) -> dict:
    """The curves' shape and limits, each cooling's profiles, and the
    curves in force."""
    return d.fans.status()


@routes.post("/api/fan/profiles/{op}")
def edit_profiles(d: DaemonDep, op: Literal["save", "rename", "delete"],
                  payload: Payload = None):
    """The user's fan profiles of a cooling. Which is in force is the
    preset's to say; saving the one in force writes it."""
    return reply(*d.fans.edit(op, payload or {}))
