# SPDX-License-Identifier: MIT
"""
hydroc.server.app — the daemon's HTTP surface, as a FastAPI app.

Its routes (hydroc.server.routes), each behind the guard
(hydroc.server.routing), then the page (web/), from the same origin.
"""

from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from hydroc.server.consts_server import NEXT_DIR, NEXT_PATH, PAGE_DIR
from hydroc.server.daemon import Daemon
from hydroc.server.guard import HostCheck
from hydroc.server.routes import ROUTERS


class NoStore:
    """Cache-Control: no-store on every reply: the page and its readings
    are this moment's, and an update must reach an open window."""

    def __init__(self, app) -> None:
        self._app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            return await self._app(scope, receive, send)

        async def send_no_store(message) -> None:
            if message["type"] == "http.response.start":
                message["headers"] = [*message.get("headers", []),
                                      (b"cache-control", b"no-store")]
            await send(message)

        await self._app(scope, receive, send_no_store)


def create_app(daemon: Daemon) -> FastAPI:
    """The app for `daemon`: its routes, then its page."""
    app = FastAPI(title="HydroControl", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.daemon = daemon
    for router in ROUTERS:
        app.include_router(router)
    app.add_middleware(NoStore)
    app.add_middleware(HostCheck)          # outermost: before anything is read
    # The new page first: a mount answers every path under its prefix.
    app.mount(NEXT_PATH, StaticFiles(directory=os.path.join(daemon.ui_dir, NEXT_DIR),
                                     html=True, check_dir=False), name="next")
    app.mount("/", StaticFiles(directory=os.path.join(daemon.ui_dir, PAGE_DIR), html=True),
              name="ui")
    return app
