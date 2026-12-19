# SPDX-License-Identifier: MIT
"""
engine.server.feed — the daemon's readings as its clients see them, asked
for (/api/telemetry, /api/stats) or told (/api/events): one composition,
so a reading on the stream is the same reply its GET would have been.
"""

from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING

from engine.server.models.events import Topic
from engine.server.models.system import Stats, Telemetry
from engine.support import stats
from engine.support.health import diagnose
from engine.support.models import Figures

if TYPE_CHECKING:
    from engine.server.daemon import Daemon

# What a client follows in the readings, and the parts whose replies change
# with it: a button press puts a preset in force, the curves are read, the
# dock connects, the machine is unplugged, the firmware gate is answered.
MARKS: dict[str, tuple[Topic, ...]] = {
    "preset_seq": ("performance", "system"),
    "fan_seq": ("fans",),
    "cooling": ("dock", "performance", "fans", "system"),
    "power_source": ("battery", "performance", "system"),
    "held": ("system",),
}


def telemetry(d: Daemon, readings: dict) -> Telemetry:
    """The readings, with what a client follows in them."""
    return Telemetry.model_validate(
        {**readings, "preset_seq": d.presets.seq, "fan_seq": d.hw.fan_state.seq,
         "cooling": d.cooling_now(), "held": d.gate.held})


def figures(d: Daemon, items: str, readings: dict | None = None) -> Stats:
    """The figures `items` names (comma-separated; all if none), read only
    from what they need: the GPU is asked only for its own figures, the dock
    only for its. `readings` when the caller has them already."""
    chosen = stats.pick(items)
    needs = {s.needs for s in chosen}
    profile = d.load()[0]
    tel = readings if readings is not None else d.readings(gpu=stats.GPU in needs)
    f = Figures(tel=tel, dock=d.ask_dock({"op": "status"}) if stats.DOCK in needs else {},
                charge_stop=d.hw.charge_stop(profile))
    return Stats(rows=[s.row(f) for s in chosen], preset_seq=d.presets.seq,
                 poll_ms=interval_ms(d))


def needs_gpu(items: str | None) -> bool:
    """Whether the figures `items` names (None: none) need the GPU read."""
    return items is not None and any(s.needs == stats.GPU for s in stats.pick(items))


def interval_ms(d: Daemon) -> int:
    """How often a client is told the readings: the faster source's
    interval, as picked in Settings (POST /api/monitoring)."""
    return min(d.monitoring.intervals(d.load()[0]).values())


def changed_marks(was: dict | None, now: Telemetry) -> list[Topic]:
    """The parts whose replies changed with the readings' marks since `was`."""
    if was is None:
        return []
    topics: list[Topic] = []
    for key, parts in MARKS.items():
        if was.get(key) != getattr(now, key):
            topics += [t for t in parts if t not in topics]
    return topics


def marks(tel: Telemetry) -> dict:
    """The marks in a reading, to compare with the next."""
    return {key: getattr(tel, key) for key in MARKS}


def settings_print(d: Daemon) -> str:
    """A digest of what the hardware holds, how far it is from the saved
    settings, and the health checks: what changes without anyone asking
    the daemon (a key on the keyboard, a module unloaded)."""
    profile, src = d.load()
    held = d.hw.read_state()
    checks = [(c["name"], c["ok"]) for c in diagnose(d.hw)]
    text = json.dumps([held, d.hw.drift(profile, held), src, checks],
                      sort_keys=True, default=str)
    return hashlib.sha256(text.encode()).hexdigest()
