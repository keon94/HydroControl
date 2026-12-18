# SPDX-License-Identifier: MIT
"""The EC's split CPU and GPU fan tables, with the user's curves in them.

Measured on the HYDROC-16 G2, 2026-12-16 (EC 1.50), in the order the
vendor's Windows tool uses (facts from UCU's documentation of the chassis,
no code):

  1. the latch bit (config: fan_curve.latch), where the variant has one --
     without it the G2's EC took the tables for the CPU fan only, and the
     GPU fan stopped;
  2. the CPU table, a pause, the GPU table, a pause;
  3. the switch on (config: fan_curve.switch; fanswitch.py has both ways).

Release is the same backwards: the switch off, the tables zeroed as found
unless the switch keeps them, then the latch, unless something else holds
it. The G2's firmware had its fans back within a second.

A table is 16 points of up °C, down °C and duty (duty_full = 100 %); the
points after a curve are marked unused (0xFF) at full duty.

The registers are the variant's, by name: fan_<fan>_up, fan_<fan>_down,
fan_<fan>_duty, fan_universal, fan_enable and the latch's.

Reading both tables is ~100 EC accesses of 6 ms or more, and every page of
the app asks. So the curves last read or written are kept, and a read
only checks the switches, the latch and each fan's first duty byte (five
accesses): a table the EC lost reads 0 there, and is read again.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Mapping

from vendors.chassis.uniwill.ec import EC
from vendors.chassis.uniwill.fanswitch import SWITCHES
from vendors.chassis.uniwill.models import FanTable, FanTableConfig
from vendors.models import FanCurves, FanPoint

UNUSED = 0xFF                       # the vendor's own end-of-table marker

Curves = Mapping[str, tuple[FanPoint, ...]]


class FanTableError(RuntimeError):
    """A curve the tables can't take, or a write the EC didn't."""


class FanTables:
    """Puts curves in the EC's fan tables and gives the fans back."""

    def __init__(self, ec: EC, config: FanTableConfig, *,
                 sleep: Callable[[float], None] | None = None):
        self.ec = ec
        self.config = config
        self._sleep = sleep or time.sleep
        self.switch = SWITCHES[config.switch](ec, self._pause)
        # The curves in the tables, and each fan's first duty byte, as last
        # read or written. _gen is odd while a write runs: a read that
        # overlapped one doesn't keep what it saw.
        self._lock = threading.Lock()
        self._gen = 0
        self._known: dict[str, tuple[FanPoint, ...]] | None = None
        self._marks: dict[str, int] = {}

    # -- what they take --------------------------------------------------------

    def spec(self) -> FanCurves:
        """The curves' limits and the presets, from config."""
        c = self.config
        return FanCurves(fans=c.fans, min_points=c.min_points, max_points=c.max_points,
                         min_duty=c.min_duty, max_temp_c=c.max_temp_c,
                         presets=c.presets, note=c.note)

    # -- what's in force -------------------------------------------------------

    def latched(self) -> bool:
        """Whether the latch bit is set, whoever set it; True where the
        tables need none."""
        c = self.config
        if c.latch_register is None:
            return True
        return bool(self.ec.read(c.latch_register)
                    & self.ec.mask(c.latch_register, c.latch_field))

    def in_force(self) -> bool:
        """Whether the EC is following the tables: both switches on."""
        split = self.ec.read("fan_universal") & self.ec.mask("fan_universal", "split")
        custom = self.ec.read("fan_enable") & self.ec.mask("fan_enable", "custom")
        return bool(split and custom)

    def current(self) -> dict[str, tuple[FanPoint, ...]] | None:
        """The curves in the tables, or None while the firmware's run.
        Read from the EC only when what's kept no longer matches it."""
        with self._lock:
            gen, known = self._gen, self._known
        if not (self.in_force() and self.latched()):
            return None
        marks = {fan: self._first_duty(fan) for fan in self.config.fans}
        if known is not None and marks == self._marks:
            return known
        curves = {fan: self._decode(fan) for fan in self.config.fans}
        self._keep(curves, marks, gen=gen)
        return curves

    # -- writing ---------------------------------------------------------------

    def put(self, curves: Curves) -> None:
        """Put `curves` (one per fan) in force, in the measured order."""
        tables = {fan: self._encode(fan, curves) for fan in self.config.fans}
        self._begin()
        try:
            self._take_latch()
            for fan, table in tables.items():
                self._write(fan, table)
                self._pause()
            self.switch.on()
        except BaseException:
            self._end()
            raise
        # Every byte was read back as written: these are what's there.
        self._end(curves={fan: tuple(curves[fan]) for fan in tables},
                  marks={fan: t.duty[0] for fan, t in tables.items()})

    def release(self, *, keep_latch: bool) -> None:
        """Give the fans back to the firmware. `keep_latch`: something else
        (the GPU's power) still needs the latch bit."""
        self._begin()
        try:
            self._release(keep_latch=keep_latch)
        finally:
            self._end()

    def put_stock(self, tables: Curves) -> None:
        """Write the firmware's own tables for a mode (config:
        fan_curve.mode_tables), every slot as given, and switch them on.
        They're the vendor's, read off the machine, so not held to the
        limits a user's curve is."""
        self._begin()
        try:
            for fan in self.config.fans:
                self._write(fan, self._raw(fan, tables[fan]))
                self._pause()
            self.switch.on()
        finally:
            self._end()

    def _release(self, *, keep_latch: bool) -> None:
        self.switch.off()
        if not self.switch.keeps_tables:
            for fan in self.config.fans:
                n = self._length(fan)
                self._write(fan, FanTable(bytes(n), bytes(n), bytes(n)))
        if not keep_latch and self.config.latch_register is not None and self.latched():
            reg = self.config.latch_register
            bit = self.ec.mask(reg, self.config.latch_field)
            self.ec.write(reg, self.ec.read(reg) & ~bit)

    # -- what's kept ------------------------------------------------------------

    def _begin(self) -> None:
        """A write starts: nothing kept, and _gen odd until it ends."""
        with self._lock:
            self._gen += 1
            self._known, self._marks = None, {}

    def _end(self, *, curves: dict | None = None, marks: dict | None = None) -> None:
        """A write ends; `curves` are what it left, if it finished."""
        with self._lock:
            self._gen += 1
            if curves is not None:
                self._known, self._marks = curves, marks or {}

    def _keep(self, curves: dict, marks: dict, *, gen: int) -> None:
        """Keep a reading, unless a write started or ran since it began."""
        with self._lock:
            if gen == self._gen and gen % 2 == 0:
                self._known, self._marks = curves, marks

    def _first_duty(self, fan: str) -> int:
        return self.ec.transport.read(self.ec.registers[f"fan_{fan}_duty"]["addr"])

    # -- the steps -------------------------------------------------------------

    def _pause(self) -> None:
        self._sleep(self.config.settle_s)

    def _length(self, fan: str) -> int:
        return self.ec.registers[f"fan_{fan}_up"]["length"]

    def _write(self, fan: str, table: FanTable) -> None:
        for part, data in table.parts().items():
            self.ec.write_table(f"fan_{fan}_{part}", data)

    def _take_latch(self) -> None:
        if self.config.latch_register is not None and not self.latched():
            reg = self.config.latch_register
            bit = self.ec.mask(reg, self.config.latch_field)
            self.ec.write(reg, self.ec.read(reg) | bit)

    # -- the bytes -------------------------------------------------------------

    def _check(self, fan: str, pts: tuple[FanPoint, ...] | None) -> tuple[FanPoint, ...]:
        """The limits checked here too: the engine checks first, but
        nothing reaches the EC unchecked."""
        c = self.config
        if not pts or not c.min_points <= len(pts) <= c.max_points:
            raise FanTableError(f"{fan}: {len(pts or ())} points; the tables take "
                                f"{c.min_points}-{c.max_points}")
        for i, p in enumerate(pts):
            if not c.min_duty <= p.duty <= 100 or not 0 <= p.up_c <= c.max_temp_c:
                raise FanTableError(f"{fan}[{i}]: {p.duty} % from {p.up_c} °C is "
                                    f"outside {c.min_duty}-100 %, 0-{c.max_temp_c} °C")
        return pts

    def _encode(self, fan: str, curves: Curves) -> FanTable:
        """One fan's curve as its table, padded with unused points at full duty."""
        pts = self._check(fan, curves.get(fan))
        full = self.config.duty_full
        pad = self._length(fan) - len(pts)
        return FanTable(up=bytes([p.up_c for p in pts] + [UNUSED] * pad),
                        down=bytes([p.down_c for p in pts] + [UNUSED] * pad),
                        duty=bytes([round(p.duty * full / 100) for p in pts] + [full] * pad))

    def _raw(self, fan: str, pts: tuple[FanPoint, ...]) -> FanTable:
        """A table given slot for slot, duty scaled to duty_full."""
        if len(pts) != self._length(fan):
            raise FanTableError(f"{fan}: {len(pts)} slots; the table has {self._length(fan)}")
        full = self.config.duty_full
        return FanTable(up=bytes(p.up_c for p in pts), down=bytes(p.down_c for p in pts),
                        duty=bytes(min(full, round(p.duty * full / 100)) for p in pts))

    def _decode(self, fan: str) -> tuple[FanPoint, ...]:
        """One fan's table back as points, up to the first unused one."""
        up, down, duty = (self.ec.read(f"fan_{fan}_{part}") for part in ("up", "down", "duty"))
        full = self.config.duty_full
        out = []
        for u, dn, du in zip(up, down, duty):
            if u == UNUSED:
                break
            out.append(FanPoint(u, dn, round(du * 100 / full)))
        return tuple(out)
