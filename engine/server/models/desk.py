# SPDX-License-Identifier: MIT
"""
engine.server.models.desk — the keyboard's lock keys and the panel's
factory colour profile.
"""

from __future__ import annotations

from typing import Literal

from pydantic import ConfigDict, Field

from engine.server.models.base import ApiModel, Done, Request, Running


class LockDefaults(ApiModel):
    """What each lock is set to as a session starts; None: left alone."""

    num: bool | None = None
    caps: bool | None = None


class Locks(ApiModel):
    """The keyboard's locks now (None: unreadable), where they're read
    from, the defaults, and the watcher that puts them in force."""

    available: bool
    device: str | None = None
    source: str | None = None
    num: bool | None = None
    caps: bool | None = None
    error: str | None = None
    defaults: LockDefaults
    session_watcher: Running


class LockChoice(Request):
    """true or false sets the lock now and saves it as the default; null
    clears the default and touches nothing."""

    lock: Literal["num", "caps"]
    on: bool | None = None


class LockSet(Done):
    """How the lock went (`was` and `now`), where the default was saved
    (or why not), and the locks after."""

    lock: str
    was: bool | None = None
    now: bool | None = None
    changed: bool | None = None
    persisted: str | None = None
    locks: Locks


class Panel(ApiModel):
    """The built-in panel: its connector, its EDID id and name."""

    connector: str
    panel_id: str
    name: str | None = None


class StoredProfile(ApiModel):
    """The factory profile stored for the panel: where, from where, when
    (seconds since the epoch), and its header."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    path: str
    panel_id: str | None = None
    source: str | None = None
    stored: int | None = None
    size: int | None = None
    version: str | None = None
    profile_class: str | None = Field(default=None, alias="class")
    colour_space: str | None = None
    pcs: str | None = None
    description: str | None = None


class Icc(ApiModel):
    """The panel, its stored profile and the Hyprland rule that uses it;
    `error` when there's no built-in panel."""

    panel: Panel | None = None
    stored: StoredProfile | None = None
    hyprland_rule: str | None = None
    error: str | None = None


class IccFetched(Done):
    icc: Icc | None = None
