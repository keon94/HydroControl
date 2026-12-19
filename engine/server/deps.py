# SPDX-License-Identifier: MIT
"""
engine.server.deps — what a route is given: the daemon, and how to reply.
"""

from __future__ import annotations

from typing import Annotated, TypeVar

from fastapi import Depends, Request
from fastapi.responses import JSONResponse

from engine.server.daemon import Daemon
from engine.server.models.base import ApiModel, Failure

M = TypeVar("M", bound=ApiModel)


async def get_daemon(request: Request) -> Daemon:
    return request.app.state.daemon


# A route's daemon: `def route(d: DaemonDep)`.
DaemonDep = Annotated[Daemon, Depends(get_daemon)]



def fail(error: str, code: int) -> JSONResponse:
    """A request refused, with why, as a Failure."""
    return JSONResponse(Failure(error=error).model_dump(exclude_none=True), code)


def answer(model: type[M], result: tuple[dict, int]) -> M | JSONResponse:
    """A service's (body, code) as the route's reply: `model` when it did
    what was asked, else the Failure it gave with its code."""
    body, code = result
    if code == 200:
        return model.model_validate(body)
    return JSONResponse(Failure.model_validate(body).model_dump(exclude_none=True), code)

