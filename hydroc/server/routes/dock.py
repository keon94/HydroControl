# SPDX-License-Identifier: MIT
"""
hydroc.server.routes.dock — the cooling dock, through its link (hydroc.lpp).

With no link (no dock in config/, no bleak, turned off) each reply says
"running": False and why, and the app hides the dock.
"""

from __future__ import annotations

from pydantic import BaseModel

from hydroc.server.deps import DaemonDep, Payload
from hydroc.server.routing import router

routes = router()


def _given(payload: dict | None, *keys: str) -> dict:
    """Those of `keys` the body has: a key left out is a thing not changed."""
    return {k: payload[k] for k in keys if payload and k in payload}


@routes.get("/api/lpp")
def status(d: DaemonDep) -> dict:
    return d.lpp({"op": "status"})


@routes.post("/api/lpp/curves")
def curves(d: DaemonDep, payload: Payload = None) -> dict:
    """"fan" and "pump", each given: its curve, or null for the system's.
    The dock's link checks them."""
    return d.lpp({"op": "curves", **_given(payload, "fan", "pump")})


@routes.post("/api/lpp/light")
def light(d: DaemonDep, payload: Payload = None) -> dict:
    """"effect": "system", "off" or one of the dock's, and "color" for one.
    Kept whether the dock is connected or not."""
    return d.lpp({"op": "light", **_given(payload, "effect", "color")})


class Prime(BaseModel):
    cancel: bool = False


@routes.post("/api/lpp/prime")
def prime(d: DaemonDep, body: Prime | None = None) -> dict:
    """The dock's fill routine (about a minute), or with "cancel" stopped.
    It runs on the link's loop; this returns at once."""
    return d.lpp({"op": "prime_cancel" if body and body.cancel else "prime"})


@routes.post("/api/lpp/disconnect")
def disconnect(d: DaemonDep) -> dict:
    """The link dropped, so the cooling turns to air on its own."""
    return d.lpp({"op": "disconnect"})


@routes.post("/api/lpp/reconnect")
def reconnect(d: DaemonDep) -> dict:
    """A rescan, then connect: it can take the scan's timeout twice over."""
    return d.lpp({"op": "reconnect"}, timeout=40.0)
