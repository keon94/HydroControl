# SPDX-License-Identifier: MIT
"""
engine.server.models.events — what the daemon tells its clients unasked, on
/api/events: each event one of these, told apart by `kind`.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field

from engine.server.models.base import ApiModel
from engine.server.models.system import Stats, Telemetry

# A part of the machine whose replies may have changed: the routers' tags
# (engine.server.routes), so a client knows which of its GETs to send again.
Topic = Literal["system", "performance", "fans", "dock", "lighting", "battery", "desk"]
TOPICS: tuple[Topic, ...] = ("system", "performance", "fans", "dock", "lighting",
                             "battery", "desk")


class TelemetryEvent(ApiModel):
    """The readings, once a sample: what /api/telemetry answers."""

    kind: Literal["telemetry"] = "telemetry"
    telemetry: Telemetry


class StatsEvent(ApiModel):
    """The figures the stream was opened for, once a sample: what
    /api/stats answers."""

    kind: Literal["stats"] = "stats"
    stats: Stats


class ChangedEvent(ApiModel):
    """What may have changed and why: a client sends those parts' GETs
    again. On connecting, every part: the client has nothing yet."""

    kind: Literal["changed"] = "changed"
    topics: list[Topic]
    cause: str


StreamEvent = Annotated[TelemetryEvent | StatsEvent | ChangedEvent,
                        Field(discriminator="kind")]
