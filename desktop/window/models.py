# SPDX-License-Identifier: MIT
"""The window's records: what the launch check found, what the status page
says, what pkexec is to run and how it went, and the daemon's unit."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Action(StrEnum):
    """What the status page's main button does."""
    START = "start"
    REPAIR = "repair"


@dataclass(frozen=True)
class Check:
    """One finding of the health check (hydroc.support.health), as the
    window reads it."""
    name: str
    detail: str
    remedy: str = ""
    repair: str | None = None

    @classmethod
    def of(cls, found: dict) -> Check:
        """From one of diagnose()'s records."""
        return cls(name=found["name"], detail=found["detail"],
                   remedy=found.get("remedy") or "", repair=found.get("repair"))

    @property
    def told(self) -> str:
        """The finding and what to do about it, for the status page."""
        return f"{self.name}: {self.detail}.\n\n{self.remedy}".strip()


@dataclass(frozen=True)
class LaunchReport:
    """What stands between the user and a working window, by how bad it is."""
    fatal: Check | None = None
    blockers: tuple[Check, ...] = ()
    degraded: tuple[Check, ...] = ()
    error: str | None = None


@dataclass(frozen=True)
class LaunchState:
    """What the status page says, and what its main button does."""
    title: str
    detail: str
    primary: str | None = None
    action: Action | None = None
    extra: str | None = None
    close: str = "Close"


@dataclass(frozen=True)
class Command:
    """What pkexec is to run, or why nothing may be. A detached command is
    left running (the daemon itself); any other is waited on."""
    argv: tuple[str, ...] = ()
    refused: str = ""
    detached: bool = False


@dataclass(frozen=True)
class Outcome:
    """How a privileged command went."""
    ok: bool
    error: str = ""


@dataclass(frozen=True)
class UnitState:
    """The daemon's systemd unit, as systemd tells it."""
    installed: bool
    active: bool
