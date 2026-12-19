# SPDX-License-Identifier: MIT
"""
engine.server.routes.performance — presets, the machine's own modes, CPU
and GPU power, and the GPU's mode (the MUX).
"""

from __future__ import annotations

from fastapi.responses import JSONResponse

from engine.core import machine
from engine.gpu import mode as gpumode
from engine.performance import modes as nativemode
from engine.performance import power
from engine.server.deps import DaemonDep, answer, fail
from engine.server.models.performance import (Gpu, GpuChoice, GpuModeSet, NativeApplied,
                                              NativeChoice, Power, PresetApplied,
                                              PresetChoice, PresetEdited, PresetId,
                                              PresetListing, PresetOnPower, PresetRename,
                                              PresetSave, ToolRuns)
from engine.server.models.base import Request
from engine.server.routing import router

routes = router("performance")


@routes.get("/api/presets")
def presets(d: DaemonDep) -> PresetListing:
    return PresetListing.model_validate({**d.presets.listing(), "button": d.button.status()})


@routes.get("/api/tools/runs")
def tool_runs(d: DaemonDep) -> ToolRuns:
    """How each part's tools last went, with what a failed one said. A
    guarded GET (server.guard): that's what a program run as root printed."""
    return ToolRuns(ok=True, runs=d.hw.tools.last())


CHOSEN = {"app": "chosen in the app", "tray": "chosen from the tray"}


def _refused(result: dict) -> bool:
    """An apply that wrote nothing: unknown, or refused on this power source."""
    return result.get("ok") is False and "changes" not in result


@routes.post("/api/preset", response_model=PresetApplied)
def apply_preset(d: DaemonDep, body: PresetChoice) -> PresetApplied | JSONResponse:
    """Put a preset in force; it becomes its mode's active one, until
    something else puts one in force."""
    result = d.presets.apply(body.preset, cause=CHOSEN[body.via])
    if _refused(result):
        return fail(result["error"], 400)
    return PresetApplied.model_validate(result)


def _edit(d, op: str, body: Request) -> PresetEdited | JSONResponse:
    """The presets after `op`; only the keys sent, as a preset saved
    without `base` is what's in force."""
    return answer(PresetEdited, d.presets.edit(op, body.model_dump(exclude_unset=True)))


@routes.post("/api/presets/save", response_model=PresetEdited)
def save_preset(d: DaemonDep, body: PresetSave) -> PresetEdited | JSONResponse:
    return _edit(d, "save", body)


@routes.post("/api/presets/rename", response_model=PresetEdited)
def rename_preset(d: DaemonDep, body: PresetRename) -> PresetEdited | JSONResponse:
    return _edit(d, "rename", body)


@routes.post("/api/presets/delete", response_model=PresetEdited)
def delete_preset(d: DaemonDep, body: PresetId) -> PresetEdited | JSONResponse:
    return _edit(d, "delete", body)


@routes.post("/api/presets/activate", response_model=PresetEdited)
def activate_preset(d: DaemonDep, body: PresetId) -> PresetEdited | JSONResponse:
    """Make a preset its mode's active one, without putting it in force."""
    return _edit(d, "activate", body)


@routes.post("/api/presets/on-power", response_model=PresetEdited)
def set_preset_on_power(d: DaemonDep, body: PresetOnPower) -> PresetEdited | JSONResponse:
    """The preset a change to a power source puts in force."""
    return _edit(d, "on-power", body)


@routes.post("/api/native", response_model=NativeApplied)
def apply_native(d: DaemonDep, body: NativeChoice) -> NativeApplied | JSONResponse:
    """Hand the machine to the EC in one of its own modes."""
    if body.mode not in nativemode.ids(machine.get()):
        return fail(f"unknown mode {body.mode!r}", 400)
    result = d.presets.apply_native(body.mode, body.boost)
    if _refused(result):
        return fail(result["error"], 400)
    return NativeApplied.model_validate(result)


@routes.get("/api/power")
def power_limits(d: DaemonDep) -> Power:
    """CPU and GPU power: the limits, and whether they're the system's."""
    return Power.model_validate(power.status(machine.get(), d.load()[0]))


@routes.get("/api/gpu", response_model_exclude_unset=True)
def gpu_mode() -> Gpu:
    return Gpu.model_validate(gpumode.status())


@routes.post("/api/gpu/set", response_model=GpuModeSet, response_model_exclude_unset=True)
def set_gpu_mode(body: GpuChoice) -> GpuModeSet | JSONResponse:
    """Not part of /api/apply on purpose: everything that touches is EC
    state a power cycle undoes, and this writes non-volatile firmware. It
    has its own route and its own confirm, so no stray settings dict can
    reach it."""
    try:
        return GpuModeSet.model_validate(gpumode.set_mode(
            body.mode, confirm=body.confirm, acknowledge_risks=body.acknowledge_risks))
    except gpumode.GpuModeError as e:
        return fail(str(e), 400)
    except OSError as e:
        return fail(f"firmware write failed: {e}", 500)
