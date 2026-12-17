# SPDX-License-Identifier: MIT
"""
hydroc.server.routes.battery — battery lighting and Power Saver.
"""

from __future__ import annotations

from pydantic import BaseModel

from hydroc.server.deps import DaemonDep, reply
from hydroc.server.routing import router

routes = router()


class Mode(BaseModel):
    mode: str | None = None


@routes.get("/api/battery-lighting")
def lighting(d: DaemonDep) -> dict:
    return d.power.lighting_status()


@routes.post("/api/battery-lighting")
def set_lighting(d: DaemonDep, body: Mode):
    return reply(*d.power.set_lighting(body.mode))


@routes.get("/api/power-saver")
def saver(d: DaemonDep) -> dict:
    return _with_rtx(d, d.power.saver_status())


@routes.post("/api/power-saver")
def set_saver(d: DaemonDep, body: Mode):
    res, code = d.power.set_saver(body.mode)
    return reply(_with_rtx(d, res) if code == 200 else res, code)


def _with_rtx(d, status: dict) -> dict:
    """With the discrete GPU's state: the one thing Power Saver can't make
    sleep is a GPU something holds open, and this names what does."""
    return {**status, "rtx": d.rtx.status()}
