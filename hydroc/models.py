# SPDX-License-Identifier: MIT
"""The records hydroc/ passes around. Data only: each module that uses one
keeps the table of them and the logic.

(The Layout record in nativemode.py goes with the G1's code in step 5.)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from vendors.models import Variant


@dataclass(frozen=True)
class Dep:
    """An optional Python dependency, checked the way the service sees it."""
    label: str
    probe: str          # python source; exit 0 = present, prints a detail line
    remedy: str
    optional: bool = True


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
class Lock:
    """A lock key: how to press it, where its LED is, and where the profile
    keeps its default."""
    key_code: int                    # linux/input-event-codes.h: KEY_NUMLOCK
    led: str                         # the LED's suffix: <input>::numlock
    profile_key: str                 # numlock_default


@dataclass(frozen=True)
class LightbarMode:
    """A chin bar effect, as the ITE 8233 takes it."""
    code: int                        # the effect byte
    source: int                      # the colour source: LB_SOURCE_*
    colour_from: str | None          # "slot", "list", or None: its own colours


@dataclass(frozen=True)
class DisplayMode:
    """A display colour mode and its factory parameters."""
    name: str
    params: dict                     # brightness, red, green, blue, temperature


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
