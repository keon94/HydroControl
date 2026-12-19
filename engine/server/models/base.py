# SPDX-License-Identifier: MIT
"""
engine.server.models.base — what every model of the API is, and the reply
to a request that failed.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict


class ApiModel(BaseModel):
    """A request or reply of the API: only the keys it declares."""

    model_config = ConfigDict(extra="forbid")


class Request(ApiModel):
    """What a client sends: only the keys declared, each of its own type
    (true is not 1, "5" not 5)."""

    model_config = ConfigDict(extra="forbid", strict=True)


class Failure(ApiModel):
    """A request that didn't do what it asked, and why. A refusal by the
    guard says which: `token` when the token was missing or wrong, `held`
    while the firmware gate holds every write."""

    ok: Literal[False] = False
    error: str
    token: bool | None = None
    held: bool | None = None


class Done(ApiModel):
    """A request that did what it asked, or didn't, and why not."""

    ok: bool
    error: str | None = None


class Running(ApiModel):
    """A thread of the daemon's: whether it runs, and why not."""

    running: bool
    error: str | None = None
