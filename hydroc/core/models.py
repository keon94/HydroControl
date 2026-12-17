# SPDX-License-Identifier: MIT
"""The records the engine's core passes around. Data only: the module that
uses one keeps the logic.
"""

from __future__ import annotations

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
