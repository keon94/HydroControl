# SPDX-License-Identifier: MIT
"""
hydroc.server.routes.desk — the keyboard's lock keys, the panel's colour
profile, and the display (refresh, scaling), through the user's session.
"""

from __future__ import annotations

from pydantic import BaseModel

from hydroc.core import machine
from hydroc.display import colorprofile
from hydroc.display import daemon as displayd
from hydroc.keyboard import lockkeys
from hydroc.server.daemon import Daemon
from hydroc.server.deps import DaemonDep, Payload, reply
from hydroc.server.routing import router

routes = router()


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
def locks(d: DaemonDep) -> dict:
    return _locks(d)


class Lock(BaseModel):
    lock: str = ""
    on: bool | None = None


@routes.post("/api/locks")
def set_lock(d: DaemonDep, body: Lock):
    """true or false sets the lock now and saves it as the default; null
    clears the default and touches nothing. A set that didn't take is not
    saved: a default the keyboard won't hold would fail every session."""
    if body.lock not in lockkeys.LOCKS:
        return reply({"ok": False, "error": "want {lock: num|caps, on: true|false|null}"}, 400)
    result = {"ok": True, "lock": body.lock}
    if body.on is not None:
        result = lockkeys.set_lock(body.lock, body.on)
        if not result["ok"]:
            return {**result, "locks": _locks(d)}
    profile, _ = d.load()
    profile[lockkeys.LOCKS[body.lock].profile_key] = body.on
    try:
        result["persisted"] = d.save(profile)
    except OSError as e:
        result["persisted"] = f"failed: {e}"
    return {**result, "locks": _locks(d)}


@routes.get("/api/icc")
def icc() -> dict:
    return colorprofile.status()


@routes.post("/api/icc/fetch")
def fetch_icc() -> dict:
    """The panel's factory colour profile, fetched and stored: the Windows
    app's "Restore", done here because only root can read the serial."""
    source = machine.peripherals().panel
    if source is None:
        return {"ok": False, "error": "this machine has no factory colour profile "
                                      "server in config/"}
    panel = colorprofile.internal_panel()
    if not panel:
        return {"ok": False, "error": "built-in panel not found"}
    try:
        _, data, _ = colorprofile.fetch(panel["panel_id"], colorprofile.system_serial(),
                                        colorprofile.ethernet_mac(), source.url)
        colorprofile.store(panel["panel_id"], data, source.source)
    except (colorprofile.ColorProfileError, OSError) as e:
        return {"ok": False, "error": str(e), "icc": colorprofile.status()}
    return {"ok": True, "icc": colorprofile.status()}


@routes.get("/api/display")
def display() -> dict:
    """From a user-session service (Wayland), by its socket: root never
    resolves the user's $HOME."""
    return displayd.call({"op": "status"})


@routes.post("/api/display")
def set_display(payload: Payload = None) -> dict:
    keys = ("mode", "params", "reset")
    return displayd.call({"op": "set", **{k: payload[k] for k in keys
                                          if payload and k in payload}})
