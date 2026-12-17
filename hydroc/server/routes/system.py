# SPDX-License-Identifier: MIT
"""
hydroc.server.routes.system — the daemon and the machine as a whole: what
is there, its readings and state, its health and repair, the firmware gate,
and the saved profile.
"""

from __future__ import annotations

import logging
import os
import subprocess

from pydantic import BaseModel

from hydroc.core import found
from hydroc.server.deps import DaemonDep, Payload, reply
from hydroc.server.routing import router
from hydroc.support import stats
from hydroc.support.health import diagnose
from hydroc.support.logs import log_changes
from hydroc.support.models import Figures

log = logging.getLogger("hydroc.server")
routes = router()


@routes.get("/api/status")
def status(d: DaemonDep) -> dict:
    return d.hw.status()


@routes.get("/api/telemetry")
def telemetry(d: DaemonDep, gpu: int = 0) -> dict:
    """The readings, with the count of presets put in force, the fan
    curves' changes, the cooling and the power source, so an open window
    sees a button press, the curves read or written, the dock connecting
    or the machine unplugged within a second rather than at its next full
    refresh. `gpu=1` adds the GPU's figures."""
    return {**d.readings(gpu=bool(gpu)),
            "preset_seq": d.presets.seq, "fan_seq": d.hw.fan_state.seq,
            "cooling": d.cooling_now(), "held": d.gate.held}


@routes.get("/api/stats/catalog")
def stats_catalog() -> dict:
    """Every figure a client can show, by section."""
    return stats.catalog()


@routes.get("/api/stats")
def stats_now(d: DaemonDep, items: str = "") -> dict:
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
    return {"rows": [s.row(f) for s in chosen], "preset_seq": d.presets.seq,
            "poll_ms": min(d.monitoring.intervals(profile).values())}


@routes.get("/api/state")
def state(d: DaemonDep) -> dict:
    """The hardware, the saved profile and the drift between them, from one
    reading: two would mean two passes over the EC per poll, and a drift
    computed against a snapshot the caller never saw."""
    profile, src = d.load()
    now = d.hw.read_state()
    return {"state": now, "profile": profile, "profile_source": src,
            "drift": d.hw.drift(profile, now), "status": d.hw.status(),
            "monitoring": d.monitoring.status(profile),
            "charge_estimate": d.charge_samples.status(profile), "ui": d.ui.get()}


@routes.post("/api/charge-estimate")
def set_charge_estimate(d: DaemonDep, body: Payload):
    """How many of the EC's steps the battery's rate is averaged over:
    {"samples": n}."""
    return reply(*d.charge_samples.set(body or {}))


@routes.post("/api/monitoring")
def set_monitoring(d: DaemonDep, body: Payload):
    """How often each source is read: {"ec": ms, "kernel": ms}, either."""
    return reply(*d.monitoring.set(body or {}))


@routes.get("/api/health")
def health(d: DaemonDep) -> dict:
    checks = diagnose(d.hw)
    failed = [c for c in checks if not c["ok"] and not c["optional"]
              and not c.get("unknown")]
    return {"checks": checks, "ok": not failed, "failed": len(failed),
            "repairable": any(c.get("repair") for c in failed)}


@routes.get("/api/found")
def found_at_boot() -> dict:
    """What the hardware held before the boot apply wrote to it."""
    return found.read() or {"none": True}


@routes.get("/api/services")
def services(d: DaemonDep) -> dict:
    return d.services.status()


@routes.get("/api/gate")
def gate(d: DaemonDep) -> dict:
    return d.gate.status()


class GateAnswer(BaseModel):
    choice: str = ""


@routes.post("/api/gate")
def answer_gate(d: DaemonDep, body: GateAnswer | None = None) -> dict:
    return d.gate.answer((body or GateAnswer()).choice)


class Apply(BaseModel):
    settings: dict | None = None
    persist: bool = False
    dry_run: bool = False


@routes.post("/api/apply")
def apply(d: DaemonDep, body: Apply | None = None) -> dict:
    """Bring the hardware to `settings`, or to the saved profile.

    With `persist`, a change of intent: applied against the profile it
    replaces, so a group handed back to the system is released, and
    recorded in it, as the hardware holds it, else drift() would report
    the user's own change and Re-apply would undo it. Without, Re-apply:
    the hardware restored to the profile, which stays as it is."""
    body = body or Apply()
    saved, _ = d.load()
    desired = saved if body.settings is None else body.settings
    persist = body.persist and not body.dry_run
    changes = d.hw.apply(desired, dry_run=body.dry_run,
                         previous=saved if body.persist else None)
    if not body.dry_run:
        log_changes(log, "apply" if body.persist else "re-apply", changes)
    persisted = _persist(d, desired, changes) if persist else None
    return {"changes": [c.__dict__ for c in changes], "ok": all(c.ok for c in changes),
            "state": d.hw.read_state(), "persisted": persisted}


def _persist(d, desired: dict, changes: list) -> str:
    """What the hardware took, as it holds it (an odd PL4 would read back
    different forever), into the saved profile; the path, or why not."""
    failed = {c.setting for c in changes if not c.ok}
    profile, _ = d.load()
    for k, v in d.hw.normalize(desired or {}).items():
        if k not in failed:
            profile[k] = v
    try:
        return d.save(profile)
    except OSError as e:
        return f"failed: {e}"


@routes.post("/api/repair")
def repair(d: DaemonDep):
    """What `make repair` does (install/repair.py), for the checks that
    failed: rebuild the module, load it, or reload a driver whose EC stopped
    listening. Only when a check has failed, so the button can't reinstall
    a healthy system by accident. The daemon is already root."""
    from install import repair as fix
    if not fix.plan(diagnose(d.hw)):
        return reply({"ok": False, "error": "nothing to repair"}, 409)
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))))
    try:
        r = fix.run_as_subprocess(root)
    except subprocess.TimeoutExpired:
        return reply({"ok": False, "error": "the repair took too long"}, 504)
    except OSError as e:
        return reply({"ok": False, "error": str(e)}, 500)
    out = "\n".join((r.stdout + r.stderr).splitlines()[-30:])
    return {"ok": r.returncode == 0, "output": out, "checks": diagnose(d.hw)}


@routes.post("/api/profile")
def save_profile(d: DaemonDep, payload: Payload = None):
    """The saved profile, replaced by the one given."""
    try:
        path = d.save((payload or {}).get("profile", {}))
    except OSError as e:
        return reply({"ok": False, "error": str(e)}, 500)
    return {"ok": True, "path": path}
