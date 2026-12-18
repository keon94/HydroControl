# SPDX-License-Identifier: MIT
"""
hydroc.server.routes.system — the daemon and the machine as a whole: what
is there, its readings and state, its health and repair, and the firmware
gate.
"""

from __future__ import annotations

import logging
import os
import subprocess

from fastapi.responses import JSONResponse

from hydroc.core import found
from hydroc.server.deps import DaemonDep, answer, fail
from hydroc.server.models.settings import Settings, State
from hydroc.server.models.system import (Applied, Apply, ChargeEstimateChoice,
                                         ChargeEstimateSet, Found, Gate, GateAnswer,
                                         GateAnswered, Health, MonitoringChoice,
                                         MonitoringSet, Repaired, Service, StateReply,
                                         Stats, StatsCatalog, Status, Telemetry)
from hydroc.server.routing import router
from hydroc.support import stats
from hydroc.support.health import diagnose
from hydroc.support.logs import log_changes
from hydroc.support.models import Figures

log = logging.getLogger("hydroc.server")
routes = router("system")


@routes.get("/api/status")
def status(d: DaemonDep) -> Status:
    return Status.model_validate(d.hw.status())


@routes.get("/api/telemetry", response_model_exclude_unset=True)
def telemetry(d: DaemonDep, gpu: int = 0) -> Telemetry:
    """The readings, with the count of presets put in force, the fan
    curves' changes, the cooling and the power source, so an open window
    sees a button press, the curves read or written, the dock connecting
    or the machine unplugged within a second rather than at its next full
    refresh. `gpu=1` adds the GPU's figures."""
    return Telemetry.model_validate(
        {**d.readings(gpu=bool(gpu)), "preset_seq": d.presets.seq,
         "fan_seq": d.hw.fan_state.seq, "cooling": d.cooling_now(), "held": d.gate.held})


@routes.get("/api/stats/catalog")
def stats_catalog() -> StatsCatalog:
    """Every figure a client can show, by section."""
    return StatsCatalog.model_validate(stats.catalog())


@routes.get("/api/stats")
def stats_now(d: DaemonDep, items: str = "") -> Stats:
    """The figures `items` names (comma-separated; all if none), as shown,
    read only from what they need: the GPU is asked only for its own
    figures, the dock only for its. With the count of presets put in force,
    so a client sees the running one change, and how soon to ask again."""
    chosen = stats.pick(items)
    needs = {s.needs for s in chosen}
    profile = d.load()[0]
    f = Figures(tel=d.readings(gpu=stats.GPU in needs),
                dock=d.lpp({"op": "status"}) if stats.DOCK in needs else {},
                charge_stop=d.hw.charge_stop(profile))
    # How soon to ask again: the faster source's interval.
    return Stats(rows=[s.row(f) for s in chosen], preset_seq=d.presets.seq,
                 poll_ms=min(d.monitoring.intervals(profile).values()))


@routes.get("/api/state", response_model_exclude_unset=True)
def state(d: DaemonDep) -> StateReply:
    """The hardware, the saved settings and the drift between them, from
    one reading: two would mean two passes over the EC per poll, and a
    drift computed against a snapshot the caller never saw."""
    profile, src = d.load()
    held = d.hw.read_state()
    now = State.model_validate(held)
    return StateReply.model_validate({
        "state": now, "profile": Settings.of(profile, set(now.toggles or {})),
        "profile_source": src, "drift": d.hw.drift(profile, held),
        "status": d.hw.status(), "monitoring": d.monitoring.status(profile),
        "charge_estimate": d.charge_samples.status(profile), "ui": d.ui.get()})


@routes.post("/api/charge-estimate", response_model=ChargeEstimateSet)
def set_charge_estimate(d: DaemonDep, body: ChargeEstimateChoice) -> ChargeEstimateSet | JSONResponse:
    """How many of the EC's steps the battery's rate is averaged over."""
    return answer(ChargeEstimateSet, d.charge_samples.set(body.model_dump()))


@routes.post("/api/monitoring", response_model=MonitoringSet)
def set_monitoring(d: DaemonDep, body: MonitoringChoice) -> MonitoringSet | JSONResponse:
    """How often each source is read, in ms: either, or both."""
    return answer(MonitoringSet, d.monitoring.set(body.model_dump(exclude_none=True)))


@routes.get("/api/health")
def health(d: DaemonDep) -> Health:
    checks = diagnose(d.hw)
    failed = [c for c in checks if not c["ok"] and not c["optional"]
              and not c.get("unknown")]
    return Health(checks=checks, ok=not failed, failed=len(failed),
                  repairable=any(c.get("repair") for c in failed))


@routes.get("/api/found", response_model_exclude_unset=True)
def found_at_boot() -> Found:
    """What the hardware held before the boot apply wrote to it."""
    return Found.model_validate(found.read() or {"none": True})


@routes.get("/api/services", response_model_exclude_unset=True)
def services(d: DaemonDep) -> dict[str, Service]:
    """Each thing the daemon runs, by name."""
    return {name: Service.model_validate(s) for name, s in d.services.status().items()}


@routes.get("/api/gate")
def gate(d: DaemonDep) -> Gate:
    return Gate.model_validate(d.gate.status())


@routes.post("/api/gate", response_model_exclude_none=True)
def answer_gate(d: DaemonDep, body: GateAnswer | None = None) -> GateAnswered:
    return GateAnswered.model_validate(d.gate.answer((body or GateAnswer()).choice))


@routes.post("/api/apply")
def apply(d: DaemonDep, body: Apply | None = None) -> Applied:
    """Bring the hardware to `settings`, or to the saved profile.
    With `persist`, a change of intent: applied against the profile it
    replaces, so a group handed back to the system is released, and
    recorded in it, as the hardware holds it, else drift() would report
    the user's own change and Re-apply would undo it. Without, Re-apply:
    the hardware restored to the profile, which stays as it is."""
    body = body or Apply()
    saved, _ = d.load()
    desired = saved if body.settings is None else body.settings.engine()
    persist = body.persist and not body.dry_run
    changes = d.hw.apply(desired, dry_run=body.dry_run,
                         previous=saved if body.persist else None)
    if not body.dry_run:
        log_changes(log, "apply" if body.persist else "re-apply", changes)
    persisted = _persist(d, desired, changes) if persist else None
    return Applied.model_validate({
        "changes": [c.__dict__ for c in changes], "ok": all(c.ok for c in changes),
        "state": d.hw.read_state(), "persisted": persisted})


def _persist(d, desired: dict, changes: list) -> str:
    """What the hardware took, as it holds it (an odd PL4 would read back
    different forever), into the saved profile; the path, or why not."""
    failed = {c.setting for c in changes if not c.ok}
    took = {k: v for k, v in d.hw.normalize(desired or {}).items() if k not in failed}
    try:
        return d.update(lambda profile: {**profile, **took})
    except OSError as e:
        return f"failed: {e}"


@routes.post("/api/repair", response_model=Repaired)
def repair(d: DaemonDep) -> Repaired | JSONResponse:
    """What `make repair` does (install/repair.py), for the checks that
    failed: rebuild the module, load it, or reload a driver whose EC stopped
    listening. Only when a check has failed, so the button can't reinstall
    a healthy system by accident. The daemon is already root."""
    from install import repair as fix
    if not fix.plan(diagnose(d.hw)):
        return fail("nothing to repair", 409)
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))))
    try:
        r = fix.run_as_subprocess(root)
    except subprocess.TimeoutExpired:
        return fail("the repair took too long", 504)
    except OSError as e:
        return fail(str(e), 500)
    out = "\n".join((r.stdout + r.stderr).splitlines()[-30:])
    return Repaired(ok=r.returncode == 0, output=out, checks=diagnose(d.hw))
