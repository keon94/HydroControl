# SPDX-License-Identifier: MIT
"""
hydroc.server.routes.fans — the machine's fan curves and named fan profiles.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from hydroc.server.deps import DaemonDep, Payload, reply
from hydroc.server.routing import router

routes = router()


@routes.get("/api/fan")
def fans(d: DaemonDep) -> dict:
    """The curves' shape and limits, the named profiles, and the curves in
    force."""
    return d.fans.status()


class FanProfile(BaseModel):
    name: str = ""


@routes.post("/api/fan/profiles/apply")
def apply_profile(d: DaemonDep, body: FanProfile):
    """A profile's curves for the cooling in force, written."""
    return reply(*d.fans.apply(body.name))


@routes.post("/api/fan/profiles/{op}")
def edit_profiles(d: DaemonDep, op: Literal["save", "rename", "delete", "choose"],
                  payload: Payload = None):
    """The user's named fan curves, per cooling, and the one chosen for each."""
    return reply(*d.fans.edit(op, payload or {}))
