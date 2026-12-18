# SPDX-License-Identifier: MIT
"""
hydroc.server.routes.events — the one stream every client reads
(hydroc.server.broadcast): the readings, the figures it asked for, and what
changed, as Server-Sent Events, each a StreamEvent as its data.

Open like the GETs it replaces: read-only, no token.
"""

from __future__ import annotations

from collections.abc import AsyncIterable

from fastapi.sse import EventSourceResponse

from hydroc.server.broadcast import Wants
from hydroc.server.deps import DaemonDep
from hydroc.server.models.events import StreamEvent
from hydroc.server.routing import router

routes = router("events")


@routes.get("/api/events", response_class=EventSourceResponse)
async def stream(d: DaemonDep, telemetry: bool = True, gpu: bool = False,
                 stats: str | None = None) -> AsyncIterable[StreamEvent]:
    """Every part on connecting, then the readings once a sample (`gpu`:
    with the GPU's), the figures `stats` names (comma-separated; empty for
    all, absent for none) and each change, until the client goes or the
    daemon stops."""
    listener = d.broadcast.listen(Wants(telemetry=telemetry, gpu=gpu, stats=stats))
    try:
        while (event := await listener.next()) is not None:
            yield event
    finally:
        d.broadcast.leave(listener)
