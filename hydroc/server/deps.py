# SPDX-License-Identifier: MIT
"""
hydroc.server.deps — what a route is given: the daemon, and how to reply.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Body, Depends, Request
from fastapi.responses import JSONResponse

from hydroc.server.daemon import Daemon


async def get_daemon(request: Request) -> Daemon:
    return request.app.state.daemon


# A route's daemon: `def route(d: DaemonDep)`.
DaemonDep = Annotated[Daemon, Depends(get_daemon)]

# A body passed on as it came: a JSON object, or nothing (then None).
Payload = Annotated[dict | None, Body()]


def reply(body: dict, code: int = 200) -> JSONResponse:
    """A JSON reply with a status of its own."""
    return JSONResponse(body, code)
