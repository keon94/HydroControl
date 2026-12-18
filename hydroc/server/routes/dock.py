# SPDX-License-Identifier: MIT
"""
hydroc.server.routes.dock — the cooling dock, through its link (hydroc.lpp).

With no link (no dock in config/, no bleak, turned off) each reply says
"running": False and why, and the app hides the dock.
"""

from __future__ import annotations

from fastapi.responses import JSONResponse

from hydroc.server.deps import DaemonDep, answer
from hydroc.server.models.base import Request
from hydroc.server.models.dock import (Dock, DockEdited, DockProfileName, DockProfileRename,
                                       DockProfiles, DockProfileSave, Light, Prime)
from hydroc.server.models.settings import engine
from hydroc.server.routing import router

routes = router("dock")


@routes.get("/api/lpp", response_model_exclude_unset=True)
def status(d: DaemonDep) -> Dock:
    return Dock.model_validate(d.lpp({"op": "status"}))


@routes.get("/api/lpp/profiles", response_model_exclude_unset=True)
def profiles(d: DaemonDep) -> DockProfiles:
    """The dock profiles, each a fan and a pump curve, and the one in force."""
    return DockProfiles.model_validate(d.dock_profiles.status())


def _edit(d, op: str, body: Request) -> DockEdited | JSONResponse:
    """The user's dock profiles after `op`. Which is in force is the
    preset's to say; saving the one in force sends it to the dock."""
    return answer(DockEdited, d.dock_profiles.edit(op, engine(body)))


@routes.post("/api/lpp/profiles/save", response_model=DockEdited,
             response_model_exclude_unset=True)
def save_profile(d: DaemonDep, body: DockProfileSave) -> DockEdited | JSONResponse:
    return _edit(d, "save", body)


@routes.post("/api/lpp/profiles/rename", response_model=DockEdited,
             response_model_exclude_unset=True)
def rename_profile(d: DaemonDep, body: DockProfileRename) -> DockEdited | JSONResponse:
    return _edit(d, "rename", body)


@routes.post("/api/lpp/profiles/delete", response_model=DockEdited,
             response_model_exclude_unset=True)
def delete_profile(d: DaemonDep, body: DockProfileName) -> DockEdited | JSONResponse:
    return _edit(d, "delete", body)


@routes.post("/api/lpp/light", response_model_exclude_unset=True)
def light(d: DaemonDep, body: Light) -> Dock:
    """"effect": "system", "off" or one of the dock's, and "color" for one.
    Kept whether the dock is connected or not."""
    return Dock.model_validate(d.lpp({"op": "light", **body.model_dump(exclude_unset=True)}))


@routes.post("/api/lpp/prime", response_model_exclude_unset=True)
def prime(d: DaemonDep, body: Prime | None = None) -> Dock:
    """The dock's fill routine (about a minute), or with "cancel" stopped.
    It runs on the link's loop; this returns at once."""
    return Dock.model_validate(d.lpp({"op": "prime_cancel" if body and body.cancel else "prime"}))


@routes.post("/api/lpp/disconnect", response_model_exclude_unset=True)
def disconnect(d: DaemonDep) -> Dock:
    """The link dropped, so the cooling turns to air on its own."""
    return Dock.model_validate(d.lpp({"op": "disconnect"}))


@routes.post("/api/lpp/reconnect", response_model_exclude_unset=True)
def reconnect(d: DaemonDep) -> Dock:
    """A rescan, then connect: it can take the scan's timeout twice over."""
    return Dock.model_validate(d.lpp({"op": "reconnect"}, timeout=40.0))
