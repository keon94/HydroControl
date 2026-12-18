# SPDX-License-Identifier: MIT
"""
hydroc.server.routes.battery — battery lighting and Power Saver.
"""

from __future__ import annotations

from fastapi.responses import JSONResponse

from hydroc.server.deps import DaemonDep, answer
from hydroc.server.models.battery import (BatteryLighting, BatteryLightingSet, ModeChoice,
                                          PowerSaver, PowerSaverSet)
from hydroc.server.routing import router

routes = router("battery")


@routes.get("/api/battery-lighting")
def lighting(d: DaemonDep) -> BatteryLighting:
    return BatteryLighting.model_validate(d.power.lighting_status())


@routes.post("/api/battery-lighting", response_model=BatteryLightingSet)
def set_lighting(d: DaemonDep, body: ModeChoice) -> BatteryLightingSet | JSONResponse:
    return answer(BatteryLightingSet, d.power.set_lighting(body.mode))


@routes.get("/api/power-saver")
def saver(d: DaemonDep) -> PowerSaver:
    return PowerSaver.model_validate(_with_rtx(d, d.power.saver_status()))


@routes.post("/api/power-saver", response_model=PowerSaverSet)
def set_saver(d: DaemonDep, body: ModeChoice) -> PowerSaverSet | JSONResponse:
    res, code = d.power.set_saver(body.mode)
    return answer(PowerSaverSet, (_with_rtx(d, res) if code == 200 else res, code))


def _with_rtx(d, status: dict) -> dict:
    """With the discrete GPU's state: the one thing Power Saver can't make
    sleep is a GPU something holds open, and this names what does."""
    return {**status, "rtx": d.rtx.status()}
