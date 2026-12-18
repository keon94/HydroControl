# SPDX-License-Identifier: MIT
"""What the hardware was holding before we wrote to it.

The server applies the saved settings at boot and again after every
resume, and both write stored intent into the hardware. That is correct and it
is the reason this project exists -- almost nothing here survives a power cycle
(HANDOFF, "Almost nothing persists"). But it means every observation anyone has
ever taken after a boot was taken *after* we had already overwritten whatever
the hardware came up with.

That made a real question unanswerable. Asked on 2026-09-24 whether the charging
profile persists across a reboot, the honest answer was that we could
not tell, because our own boot service writes it before anything reads it. When
the profile was seen back on Stationary after a reboot, attributing that to
"the daemon re-applied it" was a guess; the EC could equally have held it.

So: read everything first, record it, then apply as before. One extra read pass,
no change to what gets written, and the question becomes permanently answerable.
A disagreement between what we found and what we intended is not noise -- it is
the same signal `drift` reports at runtime (HANDOFF, "Intent and state are
different things"), which has twice been mistaken for a bug rather than read as
the diagnosis. The difference here is that at boot it also tells us which
settings are volatile and which are not, and that is the only way to know which
ones should be *read* rather than applied, the way GPU mode already is.
"""

from __future__ import annotations

from datetime import datetime

from hydroc.storage import consts_storage, stores
from hydroc.storage.base import Section

SECTION = "found_at_boot"

# Keys that are live readings rather than settings. Comparing them against
# stored intent would report a difference on every boot and teach everyone to
# ignore the whole record. None today: read_state() reports settings only.
IGNORE: frozenset[str] = frozenset()


def differences(found: dict, intent: dict) -> list[dict]:
    """Settings where the hardware disagreed with what we last asked for.

    Only keys present in both are compared -- intent carries settings the
    hardware cannot report, and state carries readings that are not settings.
    A reading of None is the same case: read_state() reports the key but could
    not read it, as with charge_threshold on a driver that does not expose
    it. "The hardware held None" answers nothing about persistence, and it was
    printed at every boot and resume (the v0.9.5 drift bug, in its other copy).
    Pure, so the decision can be tested without a machine.
    """
    out = []
    for key in sorted(intent):
        if key in IGNORE or found.get(key) is None:
            continue
        want, have = intent[key], found[key]
        if want != have:
            out.append({"setting": key, "intent": want, "found": have})
    return out


def record(found: dict, intent: dict, reason: str) -> dict:
    """Build the capture. Pure -- no clock, no disk, so tests can pin it."""
    return {
        "when": datetime.now().isoformat(timespec="seconds"),
        "reason": reason,
        "found": found,
        "differences": differences(found, intent),
    }


def open_found() -> Section:
    """Where the last capture is kept: the machine's store."""
    return stores.open_machine_section(SECTION, legacy=consts_storage.LEGACY_FOUND)


def write(rec: dict, kept: Section | None = None) -> str | None:
    """Keep the capture, replacing the last. Returns where, or None if it
    could not be kept.

    Never raises. This runs immediately before the boot-time apply, and a
    diagnostic that cannot be written must not stop settings being restored.
    """
    try:
        return (kept or open_found()).write(rec)
    except OSError:
        return None


def read(kept: Section | None = None) -> dict | None:
    """The last capture, or None. Never raises."""
    try:
        return (kept or open_found()).read() or None
    except OSError:
        return None


def capture(hw, intent: dict, reason: str, kept: Section | None = None) -> dict:
    """Read the hardware and save what it was holding. Never raises.

    Returns the record even when it could not be written, so a caller can still
    report the difference it found.
    """
    try:
        found = hw.read_state()
    except Exception:                                    # noqa: BLE001
        found = {}
    rec = record(found, intent, reason)
    rec["saved_to"] = write(rec, kept)
    return rec
