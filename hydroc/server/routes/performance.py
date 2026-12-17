# SPDX-License-Identifier: MIT
"""
hydroc.server.routes.performance — presets, the machine's own modes, CPU
and GPU power, and the GPU's mode (the MUX).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from hydroc.core import machine
from hydroc.gpu import mode as gpumode
from hydroc.performance import modes as nativemode
from hydroc.performance import power
from hydroc.server.deps import DaemonDep, Payload, reply
from hydroc.server.routing import router

routes = router()


@routes.get("/api/presets")
def presets(d: DaemonDep) -> dict:
    return {**d.presets.listing(), "button": d.button.status()}


@routes.get("/api/tools/runs")
def tool_runs(d: DaemonDep) -> dict:
    """How each part's tools last went, with what a failed one said. A
    guarded GET (server.guard): that's what a program run as root printed."""
    return {"ok": True, "runs": d.hw.tools.last()}


class Preset(BaseModel):
    preset: str = ""
    via: Literal["app", "tray"] = "app"       # where it was chosen, for the log


CHOSEN = {"app": "chosen in the app", "tray": "chosen from the tray"}


@routes.post("/api/preset")
def apply_preset(d: DaemonDep, body: Preset) -> dict:
    """Put a preset in force; it becomes its mode's active one, until
    something else puts one in force."""
    return d.presets.apply(body.preset, cause=CHOSEN[body.via])


@routes.post("/api/presets/{op}")
def edit_presets(d: DaemonDep, op: Literal["save", "rename", "delete", "activate",
                                           "on-power"], payload: Payload = None):
    """The user's presets, and which one is active and on each power source."""
    return reply(*d.presets.edit(op, payload or {}))


class Native(BaseModel):
    mode: str = ""
    boost: bool | None = None


@routes.post("/api/native")
def apply_native(d: DaemonDep, body: Native):
    """Hand the machine to the EC in one of its own modes."""
    if body.mode not in nativemode.ids(machine.get()):
        return reply({"ok": False, "error": f"unknown mode {body.mode!r}"}, 400)
    return d.presets.apply_native(body.mode, body.boost)


@routes.get("/api/power")
def power_limits(d: DaemonDep) -> dict:
    """CPU and GPU power: the limits, and whether they're the system's."""
    return power.status(machine.get(), d.load()[0])


@routes.get("/api/gpu")
def gpu_mode() -> dict:
    return gpumode.status()


class GpuMode(BaseModel):
    mode: str = ""
    confirm: bool = False
    acknowledge_risks: bool = False


@routes.post("/api/gpu/set")
def set_gpu_mode(body: GpuMode):
    """Not part of /api/apply on purpose: everything that touches is EC
    state a power cycle undoes, and this writes non-volatile firmware. It
    has its own route and its own confirm, so no stray settings dict can
    reach it."""
    try:
        return gpumode.set_mode(body.mode, confirm=body.confirm,
                                acknowledge_risks=body.acknowledge_risks)
    except gpumode.GpuModeError as e:
        return reply({"ok": False, "error": str(e)}, 400)
    except OSError as e:
        return reply({"ok": False, "error": f"firmware write failed: {e}"}, 500)
