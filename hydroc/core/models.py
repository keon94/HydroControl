# SPDX-License-Identifier: MIT
"""The records the engine's core passes around. Data only: the module that
uses one keeps the logic.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from vendors.models import Variant


@dataclass
class Change:
    """One setting an apply changed, or tried to."""
    setting: str
    was: object
    now: object
    ok: bool = True
    error: str = ""

    def __str__(self) -> str:
        arrow = f"{self.was!r} -> {self.now!r}"
        return (f"{self.setting}: {arrow}" if self.ok
                else f"{self.setting}: {arrow} FAILED ({self.error})")


@dataclass(frozen=True)
class DmiVerdict:
    """What DMI alone says this machine is: the installer's and the doctor's
    answer, which can't wait for the chassis to be readable."""
    variant: Variant | None          # the one variant DMI names, or None
    why: str                         # for people: why it's that, or none
    dmi: dict = field(default_factory=dict)
    config_error: str | None = None  # config/ couldn't be loaded, so no answer

    @property
    def supported(self) -> bool:
        """A variant the daemon will run (not one config/ refuses)."""
        return self.variant is not None and not self.variant.refused

    @property
    def vendor(self) -> str:
        return self.dmi.get("sys_vendor") or "unknown"

    @property
    def shown(self) -> str:
        """The machine's name: the variant's, else what DMI calls it."""
        if self.variant is not None:
            return self.variant.name
        return next((self.dmi[f] for f in ("product_sku", "product_name", "board_name")
                     if self.dmi.get(f)), "unknown")


@dataclass(frozen=True)
class Group:
    """Settings the user can take over from the firmware, all together.

    `switch` is the profile key that hands them back: True, and absent, mean
    "the system's" -- nothing in the group is written or reported as drift,
    so other software can drive it. `keys` hold the user's values, kept
    while the switch is on so turning it off again restores them."""
    capability: str
    switch: str
    keys: tuple[str, ...]
    release: str                     # the capability's method that hands it back


@dataclass(frozen=True)
class Uevent:
    """One message from the kernel: a device added, removed or changed.
    `props` is everything after the header, KEY=value, as the kernel sent it."""
    action: str                      # add, remove, change, bind, unbind, ...
    devpath: str                     # under /sys
    subsystem: str
    props: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Transition:
    """A watched state, from what it was to what it is now."""
    watch: str                       # the watch's name
    was: object
    now: object
    cause: str = ""                  # what made it read: "kernel: change ADP1", "on waking"


@dataclass
class ServiceState:
    """Where one of the process's services is (hydroc.core.services)."""
    running: bool = False
    since: float | None = None       # when it started, epoch seconds
    error: str | None = None         # why it didn't start


@dataclass
class Applied:
    """One apply of the saved settings: what it said, and whether all of it
    took (hydroc.apply)."""
    reason: str                      # boot, resume, apply
    source: str                      # the profile's path, or the built-in defaults
    changes: list[Change] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)      # what it did
    warnings: list[str] = field(default_factory=list)   # what didn't take
    ok: bool = True


@dataclass(frozen=True)
class FirmwareAsk:
    """Firmware the machine's data wasn't measured on, put to the owner
    before anything runs (hydroc.core.gate)."""
    variant: str                     # the variant's key
    name: str                        # the machine, for people
    running: dict[str, str | None]   # the unverified parts: {"ec": "1.51"}
    measured: dict[str, str]         # what their data was measured on: {"ec": "1.50"}
    note: str                        # the two in a sentence, for the log

    def to_dict(self) -> dict:
        return {"variant": self.variant, "name": self.name, "running": dict(self.running),
                "measured": dict(self.measured), "note": self.note}



@dataclass(frozen=True)
class ProfileRefs:
    """What names a fan or dock profile (a preset, for one), for a rename
    or delete of the profile to follow. users(profile, name, cooling): the
    labels of what names it; renamed(profile, old, new, cooling): `profile`
    with those naming `new`. The profile's own package knows nothing of
    what names it."""
    users: Callable[[dict, str, str | None], list[str]]
    renamed: Callable[[dict, str, str, str | None], dict]


NO_REFS = ProfileRefs(lambda profile, name, cooling: [],
                      lambda profile, old, new, cooling: profile)
