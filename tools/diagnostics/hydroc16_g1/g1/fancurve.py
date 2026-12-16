# SPDX-License-Identifier: MIT
"""The G1's fan curves (frozen, see __init__), via the EC's universal-fan-control tables.

Verified on the G1 2026-08-30 (tools/diagnostics/hydroc16_g1/FINDINGS.md
§3.6). The EC honours both the duty and the hysteresis written into 0x0F00-0x0F5F, `SPLIT_TABLES` gives the GPU fan
its own table, and `ENABLE_UNIVERSAL_FAN_CTRL` is reversible.

Three facts shape everything here:

  * **The tables ship empty and the enable bit ships clear.** Setting the bit
    first hands the fans a curve that reads zero at every temperature. Populate,
    then enable -- and the intuitive order is the dangerous one, so `enable()`
    refuses unless the tables already hold a valid curve. That rule lives in
    code, not just in the docs.
  * **The EC slews at ~1.66 duty %/s** (measured: 8.9 hwmon units per 2.1 s,
    linear). A curve change takes seconds to land. Anything that reads back
    immediately and concludes the write did nothing is measuring the ramp.
  * **Whether the EC still overrides in a thermal emergency is UNKNOWN.** With
    universal control on it is running our table, and the chassis notes established the
    firmware's own ramp lives on the same loop we are overriding. Until that is
    tested, no curve may command below MIN_DUTY and the editor enforces it. The
    stock zero-RPM band below 55 C is deliberately given up for now.
"""

from __future__ import annotations

import threading
import time

from vendors.chassis.uniwill.ec import ECUnavailable, ECWriteRejected
from vendors.chassis.uniwill.fancurve import TABLE_LEN, CurveError, validate

REG_UNIVERSAL_FAN_CTRL = 0x07C5
SPLIT_TABLES = 0x80
REG_AP_OEM_6 = 0x07C6
ENABLE_UNIVERSAL = 0x04

PWM_MAX = 200                      # the register scale; duty% * 2

# (up_t, down_t, duty) per fan -- IN THAT ORDER, and the order is the point.
#
# Corrected 2026-09-30. This tuple was unpacked as (down_t, up_t, duty), which
# put the rise threshold in the fall register and the fall in the rise. Every
# curve this project ever wrote had inverted bands.
#
# The hardware settles it. The Windows app's per-mode tables, read back off this
# machine in each mode (ec-mode-*.json):
#
#     office CPU [1]   0x0F00 = 57   0x0F10 = 48   duty = 60
#     beast  CPU [3]   0x0F00 = 65   0x0F10 = 61   duty = 80
#
# 0x0F00 always holds the LARGER value, and across the whole table
# 0x0F00[i] equals 0x0F10[i+1] (Beast) or one less (Office) -- so 0x0F10 opens
# a band and 0x0F00 closes it. That is rise and fall, and it matches what
# the G1 findings already documented ("CPU temp start / end | 0x0F10 / 0x0F00",
# "each point is {UpT, DownT, Duty} -- rise threshold, fall threshold").
#
# Stored curves do not change meaning: a point is still [up_t, down_t, duty]
# and validate() still requires down_t < up_t. Only which register each one
# lands in is fixed, so saved curves need no editing -- they will simply be
# written the right way round for the first time.
BASE = {
    "cpu": (0x0F00, 0x0F10, 0x0F20),
    "gpu": (0x0F30, 0x0F40, 0x0F50),
}

# Reading one curve is 16 points x 3 registers = 48 ECRR calls, and
# read_state() reads both. Every EC access waits out a 6 ms inter-access floor
# behind a class-level lock (ec.py: the EC is one device), so a pair of curves
# costs roughly 0.6 s of pure pacing. The UI polls every 10 s across several
# routes, which had the EC spending much of its life answering a question
# whose answer cannot have changed: a fan table only changes when something
# writes it.
#
# Opt-in, not the default. Scripts and tests that call read_curve() directly
# want the registers, not a memory of them; only read_state() asks for the
# cached value. Writes invalidate, so the daemon always sees its own changes
# immediately, and the TTL bounds how long an outside writer -- tools/diagnostics/hydroc16_g1/fan_curve.py,
# tools/diagnostics/hydroc16_g1/fan_recover.py -- can stay invisible.
CURVE_TTL_S = 5.0
_curve_cache: dict[str, tuple[float, list[list[int]]]] = {}
_curve_lock = threading.Lock()


def invalidate_curves(fan: str | None = None) -> None:
    """Drop cached curves. Called on every write; safe to call otherwise."""
    with _curve_lock:
        if fan is None:
            _curve_cache.clear()
        else:
            _curve_cache.pop(fan, None)


def read_curve(ec, fan: str, cached: bool = False) -> list[list[int]]:
    if cached:
        with _curve_lock:
            hit = _curve_cache.get(fan)
            if hit and time.monotonic() - hit[0] < CURVE_TTL_S:
                # A copy. Handing out the cached lists lets one caller's
                # mutation become every later caller's reading.
                return [p[:] for p in hit[1]]
    up_b, down_b, duty_b = BASE[fan]
    curve = [[ec.read(up_b + i), ec.read(down_b + i), ec.read(duty_b + i) // 2]
             for i in range(TABLE_LEN)]
    with _curve_lock:
        _curve_cache[fan] = (time.monotonic(), [p[:] for p in curve])
    return curve


def write_curve(ec, fan: str, curve: list[list[int]]) -> None:
    """Write a 16-point table, touching only the bytes that are wrong.

    This used to be 48 write_verify calls per fan, and write_verify is a
    write, a 50 ms settle and a read-back each -- about 60 ms a byte, so
    roughly 6 s for both fans. That is the whole reason selecting one of the
    machine's own modes took ten to fifteen seconds here when the Windows app
    does it in about one: not more work, the same work done a byte at a time
    with a sleep in the middle.

    Two changes. Read first and skip what already matches -- consecutive
    modes share most of their table, so a switch typically rewrites a third
    of it. Then verify the bytes actually written in a single pass rather
    than settling after each one. The guarantee is unchanged: every byte this
    function writes is read back and confirmed, because ECRW reports success
    for writes the EC ignores.
    """
    validate(curve, fan)
    up_b, down_b, duty_b = BASE[fan]
    want: dict[int, int] = {}
    for i, (up_t, down_t, duty) in enumerate(curve):
        want[up_b + i] = up_t
        want[down_b + i] = down_t
        want[duty_b + i] = min(PWM_MAX, duty * 2)

    invalidate_curves(fan)        # before, so a failed write cannot leave a
    try:                          # stale entry claiming the old table
        pending = {a: v for a, v in want.items() if ec.read(a) != v}
        for addr, value in pending.items():
            ec.write(addr, value)
        if pending:
            time.sleep(0.05)      # one settle for the batch, not per byte
            wrong = {a: (v, ec.read(a)) for a, v in pending.items()}
            wrong = {a: pair for a, pair in wrong.items() if pair[0] != pair[1]}
            if wrong:
                addr, (want_v, got) = next(iter(sorted(wrong.items())))
                raise ECWriteRejected(
                    f"0x{addr:04X}: wrote 0x{want_v:02X}, reads back "
                    f"0x{got:02X} ({len(wrong)} of {len(pending)} rejected)")
    finally:
        invalidate_curves(fan)


def is_enabled(ec) -> bool:
    """Read from the hardware. Never infer this from stored intent."""
    return bool(ec.read(REG_AP_OEM_6) & ENABLE_UNIVERSAL)


def is_split(ec) -> bool:
    return bool(ec.read(REG_UNIVERSAL_FAN_CTRL) & SPLIT_TABLES)


def enable(ec, split: bool = True) -> None:
    """Hand the fans over to the tables -- only if they hold a valid curve.

    Reading them back first is the whole safeguard. The tables are empty on a
    cold boot, and enabling against an empty table commands the fans off at
    every temperature.
    """
    for fan in ("cpu", "gpu") if split else ("cpu",):
        try:
            validate(read_curve(ec, fan), f"{fan} table")
        except CurveError as e:
            raise CurveError(
                f"refusing to enable universal fan control: {e}. "
                "Write a curve first -- enabling against an empty or invalid "
                "table hands the fans a curve that reads zero.") from e

    ufc = ec.read(REG_UNIVERSAL_FAN_CTRL)
    ec.write_verify(REG_UNIVERSAL_FAN_CTRL,
                    ufc | SPLIT_TABLES if split else ufc & ~SPLIT_TABLES)
    oem6 = ec.read(REG_AP_OEM_6)
    ec.write_verify(REG_AP_OEM_6, oem6 | ENABLE_UNIVERSAL)


def disable(ec) -> None:
    """Return the fans to firmware control. Safe to call unconditionally."""
    try:
        oem6 = ec.read(REG_AP_OEM_6)
        ec.write_verify(REG_AP_OEM_6, oem6 & ~ENABLE_UNIVERSAL)
        ufc = ec.read(REG_UNIVERSAL_FAN_CTRL)
        ec.write_verify(REG_UNIVERSAL_FAN_CTRL, ufc & ~SPLIT_TABLES)
    except (ECUnavailable, ECWriteRejected):
        # Best effort: a power cycle restores firmware defaults regardless, and
        # raising here would mask whatever is being cleaned up after.
        pass


def apply_curves(ec, cpu: list[list[int]], gpu: list[list[int]]) -> None:
    """Populate both tables, then enable. Never the other way round."""
    validate(cpu, "cpu")
    validate(gpu, "gpu")
    write_curve(ec, "cpu", cpu)
    write_curve(ec, "gpu", gpu)
    enable(ec, split=True)
