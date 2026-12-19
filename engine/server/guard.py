# SPDX-License-Identifier: MIT
"""
engine.server.guard — who may change the machine, and when.

This daemon runs as root, and its POST routes write the EC, non-volatile
EFI variables (/api/gpu/set) and run the installer (/api/repair). Binding
to loopback protects none of that, so every POST passes three checks,
here, ahead of any route, so no route can be added without them:

- the same site: a page the owner visits can POST to 127.0.0.1 from their
  browser, and a browser always sends Origin on a cross-origin POST and
  cannot suppress it. Host is checked too, which stops DNS rebinding: a
  name that resolves to 127.0.0.1 arrives with its own Host. A missing
  Origin is allowed: curl and scripts send none.
- the app's token (engine/security/apitoken.py): loopback is shared by
  every process and account on the machine, and only root and the user at
  the keyboard can read the token.
- the firmware gate (engine.core.gate): nothing is written until the owner
  has answered for this machine and its firmware. Answering is the one
  POST it lets through.

The log stream is read under the first two: it names devices, paths and
errors. Every other request, the page included, passes the Host check
(HostCheck, ahead of routing): a page on a name rebound to 127.0.0.1 is
then refused what it would read, too.
"""

from __future__ import annotations

import logging

from fastapi import Request
from fastapi.responses import JSONResponse

from engine.security import apitoken
from engine.server.models.base import Failure

log = logging.getLogger("openchassis.server")

# GETs that need the app as much as a POST does.
GUARDED_GETS = frozenset({"/api/logs/stream", "/api/tools/runs"})
# POSTs the firmware gate lets through: the answer to it.
UNHELD = frozenset({"/api/gate"})


class Refused(Exception):
    """A request turned away: the reply to send instead."""

    def __init__(self, code: int, body: Failure) -> None:
        super().__init__(body.error)
        self.code = code
        self.body = body

    def response(self) -> JSONResponse:
        return JSONResponse(self.body.model_dump(exclude_none=True), self.code)


def allowed(port: int) -> tuple[frozenset, frozenset]:
    """Acceptable Host and Origin values, for the port actually bound: the
    daemon can be started on another port, and the tests bind their own."""
    hosts = frozenset({f"127.0.0.1:{port}", f"localhost:{port}", f"[::1]:{port}"})
    return hosts, frozenset(f"http://{h}" for h in hosts)


def _port(scope: dict) -> int:
    server = scope.get("server")
    return server[1] if server else 0


def foreign_host(host: str | None, port: int) -> str | None:
    """Why `host`, a request's Host, isn't this daemon's, or None. None
    given is allowed: HTTP/1.0 clients send none."""
    host = (host or "").lower()
    if host and host not in allowed(port)[0]:
        return f"unexpected Host {host!r}"
    return None


def cross_site(request: Request) -> str | None:
    """Why this request comes from somewhere other than this daemon's own
    page, or None."""
    origin = request.headers.get("origin")
    if origin and origin not in allowed(_port(request.scope))[1]:
        return f"cross-origin {request.method} from {origin}"
    return foreign_host(request.headers.get("host"), _port(request.scope))


class HostCheck:
    """Every request, routes and the page alike, refused unless its Host is
    this daemon's: what stops DNS rebinding reading the replies."""

    def __init__(self, app) -> None:
        self._app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "http":
            host = dict(scope.get("headers") or []).get(b"host")
            bad = foreign_host(host.decode("latin-1") if host else None, _port(scope))
            if bad:
                log.warning("%s %s refused: %s", scope.get("method"), scope.get("path"), bad)
                reply = Refused(403, Failure(error=f"refused: {bad}")).response()
                return await reply(scope, receive, send)
        await self._app(scope, receive, send)


def check(request: Request, *, tokens: apitoken.TokenKeeper, held: bool) -> None:
    """Raise Refused if this request may not go ahead; each refusal is
    logged with why, in full."""
    path = request.url.path
    if request.method != "POST" and path not in GUARDED_GETS:
        return
    what = f"{request.method} {path}"
    bad = cross_site(request)
    if bad:
        log.warning("%s refused: %s", what, bad)
        raise Refused(403, Failure(error=f"refused: {bad}"))
    presented = request.headers.get(apitoken.HEADER)
    if not tokens.check(presented):
        log.warning("%s refused: %s", what, _token_problem(presented, tokens))
        raise Refused(403, Failure(token=False,
                                   error="refused: this needs the OpenChassis app "
                                         f"(no valid {apitoken.HEADER})"))
    if held and request.method == "POST" and path not in UNHELD:
        raise Refused(423, Failure(held=True, error=(
            "held: OpenChassis hasn't been cleared to run on this "
            "machine's firmware; answer the app's question first")))


def _token_problem(presented: str | None, tokens: apitoken.TokenKeeper) -> str:
    if not presented:
        return f"no {apitoken.HEADER} header (a client other than the app?)"
    return (f"a stale {apitoken.HEADER}: the window holds a token this daemon "
            f"didn't issue (now in {tokens.path}); reopen the app window")
