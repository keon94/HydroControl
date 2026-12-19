# SPDX-License-Identifier: MIT
"""
engine.server.routes.desk — the keyboard's lock keys and the panel's
factory colour profile.
"""

from __future__ import annotations

from engine.core import machine
from engine.display import colorprofile
from engine.keyboard import lockkeys
from engine.server.daemon import Daemon
from engine.server.deps import DaemonDep
from engine.server.models.desk import Icc, IccFetched, LockChoice, Locks, LockSet
from engine.server.routing import router

routes = router("desk")


def _locks(d: Daemon) -> dict:
    """The locks now, the defaults a session starts with, and the watcher
    that puts them there."""
    st = lockkeys.state()
    profile, _ = d.load()
    st["defaults"] = {lock: profile.get(spec.profile_key)
                      for lock, spec in lockkeys.LOCKS.items()}
    st["session_watcher"] = {"running": d.sessions.is_alive(), "error": d.sessions.error}
    return st


@routes.get("/api/locks")
def locks(d: DaemonDep) -> Locks:
    return Locks.model_validate(_locks(d))


@routes.post("/api/locks")
def set_lock(d: DaemonDep, body: LockChoice) -> LockSet:
    """true or false sets the lock now and saves it as the default; null
    clears the default and touches nothing. A set that didn't take is not
    saved: a default the keyboard won't hold would fail every session."""
    result = {"ok": True, "lock": body.lock}
    if body.on is not None:
        result = lockkeys.set_lock(body.lock, body.on)
        if not result["ok"]:
            return LockSet.model_validate({**result, "locks": _locks(d)})
    key = lockkeys.LOCKS[body.lock].profile_key
    try:
        result["persisted"] = d.update(lambda profile: {**profile, key: body.on})
    except OSError as e:
        result["persisted"] = f"failed: {e}"
    return LockSet.model_validate({**result, "locks": _locks(d)})


@routes.get("/api/icc")
def icc() -> Icc:
    return Icc.model_validate(colorprofile.status())


@routes.post("/api/icc/fetch")
def fetch_icc() -> IccFetched:
    """The panel's factory colour profile, fetched and stored: the Windows
    app's "Restore", done here because only root can read the serial."""
    source = machine.peripherals().panel
    if source is None:
        return IccFetched(ok=False, error="this machine has no factory colour profile "
                                          "server in config/")
    panel = colorprofile.internal_panel()
    if not panel:
        return IccFetched(ok=False, error="built-in panel not found")
    try:
        _, data, _ = colorprofile.fetch(panel["panel_id"], colorprofile.system_serial(),
                                        colorprofile.ethernet_mac(), source.url)
        colorprofile.store(panel["panel_id"], data, source.source)
    except (colorprofile.ColorProfileError, OSError) as e:
        return IccFetched(ok=False, error=str(e), icc=Icc.model_validate(colorprofile.status()))
    return IccFetched(ok=True, icc=Icc.model_validate(colorprofile.status()))
