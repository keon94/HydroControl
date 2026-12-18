# SPDX-License-Identifier: MIT
"""
hydroc.server.routes.fans — the machine's fan curves and named fan profiles.
"""

from __future__ import annotations

from fastapi.responses import JSONResponse

from hydroc.server.deps import DaemonDep, answer
from hydroc.server.models.base import Request
from hydroc.server.models.fans import (FanEdited, FanProfileName, FanProfileRename,
                                       FanProfileSave, Fans)
from hydroc.server.models.settings import engine
from hydroc.server.routing import router

routes = router("fans")


@routes.get("/api/fan")
def fans(d: DaemonDep) -> Fans:
    """The curves' shape and limits, each cooling's profiles, and the
    curves in force."""
    return Fans.model_validate(d.fans.status())


def _edit(d, op: str, body: Request) -> FanEdited | JSONResponse:
    """The user's fan profiles of a cooling, after `op`. Which is in force
    is the preset's to say; saving the one in force writes it."""
    return answer(FanEdited, d.fans.edit(op, engine(body)))


@routes.post("/api/fan/profiles/save", response_model=FanEdited)
def save_profile(d: DaemonDep, body: FanProfileSave) -> FanEdited | JSONResponse:
    return _edit(d, "save", body)


@routes.post("/api/fan/profiles/rename", response_model=FanEdited)
def rename_profile(d: DaemonDep, body: FanProfileRename) -> FanEdited | JSONResponse:
    return _edit(d, "rename", body)


@routes.post("/api/fan/profiles/delete", response_model=FanEdited)
def delete_profile(d: DaemonDep, body: FanProfileName) -> FanEdited | JSONResponse:
    return _edit(d, "delete", body)
