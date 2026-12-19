# SPDX-License-Identifier: MIT
"""
engine.server.routing — what every route runs through.

The guard first (engine.server.guard), then the route. A route that fails
is a traceback in the log and a 500 naming the error, not a dropped
connection; a body that isn't what the route takes is a 400 saying what
was wrong; and every POST is a line in the log saying how it went.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable

from fastapi import APIRouter, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.routing import APIRoute

from engine.server import guard
from engine.server.models.base import Failure
from engine.server.models.events import TOPICS

log = logging.getLogger("openchassis.server")


def _failed(request: Request, e: BaseException) -> JSONResponse:
    log.exception("%s %s failed", request.method, request.url.path)
    why = f"the daemon failed: {type(e).__name__}: {e} (journalctl -u openchassis-server)"
    return JSONResponse(Failure(error=why).model_dump(exclude_none=True), 500)


def _invalid(e: RequestValidationError) -> JSONResponse:
    """A body that isn't what the route takes: what was wrong, in a line."""
    why = "; ".join(f"{'.'.join(str(p) for p in err.get('loc', ())[1:]) or 'body'}: "
                    f"{err.get('msg')}" for err in e.errors())
    return JSONResponse(Failure(error=f"bad request: {why}").model_dump(exclude_none=True), 400)


def _log_post(request: Request, response: Response) -> None:
    """How a POST went: a line at info, or a warning with its error. A
    refusal said why already, in full."""
    code = response.status_code
    if request.method != "POST" or code == 403:
        return
    try:
        body = json.loads(response.body)
    except (AttributeError, ValueError):
        body = None
    route = request.url.path
    if code < 400 and not (isinstance(body, dict) and body.get("ok") is False):
        log.info("POST %s -> %d", route, code)
    else:
        err = body.get("error") if isinstance(body, dict) else None
        log.warning("POST %s -> %d: %s", route, code, err or "failed (no error given)")


def _tell_changed(request: Request, response: Response, tags: list) -> None:
    """A POST that went through may have changed its part of the machine,
    and what the hardware holds: every open stream is told to look again."""
    if request.method != "POST" or response.status_code >= 400:
        return
    topics = [t for t in (*tags, "system") if t in TOPICS]
    request.app.state.daemon.broadcast.publish(list(dict.fromkeys(topics)),
                                               f"POST {request.url.path}")


class DaemonRoute(APIRoute):
    """A route behind the guard, with its failures caught and its POSTs
    logged."""

    def get_route_handler(self) -> Callable:
        handle = super().get_route_handler()

        async def guarded(request: Request) -> Response:
            daemon = request.app.state.daemon
            try:
                guard.check(request, tokens=daemon.tokens, held=daemon.gate.held)
                response = await handle(request)
            except guard.Refused as e:
                response = e.response()
            except RequestValidationError as e:
                response = _invalid(e)
            # SystemExit too: load_profile() raises it for a profile it
            # can't read, and it would otherwise take the server down.
            except (Exception, SystemExit) as e:            # noqa: BLE001
                response = _failed(request, e)
            _log_post(request, response)
            _tell_changed(request, response, self.tags)
            return response

        return guarded



# What any route may answer instead: refused by the guard (403, or 423
# while the firmware gate holds), a body it doesn't take (400), or a request
# it couldn't do (4xx, or 5xx when the daemon failed), each a Failure.
FAILURES: dict[int | str, dict] = {
    "4XX": {"model": Failure, "description": "Refused, or not done: why"},
    "5XX": {"model": Failure, "description": "The daemon failed: why"},
}


def operation_id(route: APIRoute) -> str:
    """A route's name in the API's schema, and so in the generated clients
    (web/client, desktop/client): its part of the machine, then its function, as
    battery_set_lighting. Function names alone repeat across parts."""
    return f"{route.tags[0]}_{route.name}"


def router(part: str) -> APIRouter:
    """The routes of one part of the machine (`part`, the module's name),
    each run through DaemonRoute."""
    return APIRouter(route_class=DaemonRoute, tags=[part], responses=FAILURES,
                     generate_unique_id_function=operation_id)
