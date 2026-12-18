# SPDX-License-Identifier: MIT
"""How a variant's EC is told to follow its fan tables, and to stop.

Two ways are known, named by config's `fan_curve.switch`
(config/schema/chassis/uniwill.yaml):

- edge (HYDROC-16 G2, measured 2026-12-16): fan_universal's split with the
  whisper bits written 0b10, then fan_enable's select and custom cleared
  and custom set -- the EC reads the tables on that edge. Released, the
  tables are zeroed as they were found.
- plain (HYDROC-16 G1, how this project wrote them there): fan_universal's
  split, then fan_enable's custom bit. Released, both cleared and the
  tables kept: the G1's Office mode stops its fans over empty ones.

Each write is confirmed by reading it back (EC.write).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable

from vendors.chassis.uniwill.ec import EC


class Switch(ABC):
    """Turns the EC's following of the tables on and off."""

    keeps_tables: bool               # whether release leaves the tables be

    def __init__(self, ec: EC, pause: Callable[[], None]):
        self.ec = ec
        self._pause = pause

    @abstractmethod
    def on(self) -> None:
        """The EC follows the tables, which are already written."""

    def off(self) -> None:
        """The firmware has its fans back: custom off, then split off."""
        self._clear("fan_enable", *self._enable_fields())
        self._clear("fan_universal", "split")

    def _enable_fields(self) -> tuple[str, ...]:
        return ("custom",)

    def _clear(self, name: str, *fields: str) -> None:
        self.ec.write(name, self.ec.read(name) & ~self.ec.mask(name, *fields))
        self._pause()

    def _set(self, name: str, *fields: str) -> None:
        self.ec.write(name, self.ec.read(name) | self.ec.mask(name, *fields))
        self._pause()


class EdgeSwitch(Switch):
    """Split with whisper 0b10, then the custom edge (the G2's)."""

    keeps_tables = False

    def on(self) -> None:
        ec = self.ec
        hi, lo = (ec.mask("fan_universal", f) for f in ("whisper_hi", "whisper_lo"))
        split = ec.mask("fan_universal", "split")
        # The EC sets whisper_lo again itself: only split and hi are checked.
        ec.write("fan_universal", (ec.read("fan_universal") | split | hi) & ~lo,
                 mask=split | hi)
        self._pause()
        self._clear("fan_enable", "select", "custom")
        self._set("fan_enable", "custom")

    def _enable_fields(self) -> tuple[str, ...]:
        return ("select", "custom")


class PlainSwitch(Switch):
    """Split, then custom (the G1's)."""

    keeps_tables = True

    def on(self) -> None:
        self._set("fan_universal", "split")
        self._set("fan_enable", "custom")


SWITCHES: dict[str, type[Switch]] = {"edge": EdgeSwitch, "plain": PlainSwitch}
