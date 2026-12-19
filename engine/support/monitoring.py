# SPDX-License-Identifier: MIT
"""How often the service reads the machine's figures, for the graphs and
the statistics pane.

Two sources, each read at its own interval: what the EC answers
(temperatures, fans, the battery), whose reads cost the EC time, and what
the kernel counts (CPU load and clock, package power, the GPU's figures).
config/app.yaml bounds each; the interval in force is picked in Settings
and kept in the profile, and is the same for every window: a reading is
shared, and never taken more often than its source's interval, however
many windows ask.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from engine.core import appconfig
from engine.support.models import MonitorBounds
from engine.support.sampled import Sampled
from vendors.loader import ConfigError

log = logging.getLogger("openchassis.monitoring")

EC, KERNEL = "ec", "kernel"
KEYS = {EC: "monitor_ec_ms", KERNEL: "monitor_kernel_ms"}     # in the profile
# Only if config/app.yaml can't be read: the service still starts.
FALLBACK = {EC: MonitorBounds(500, 10000, 1000), KERNEL: MonitorBounds(250, 10000, 1000)}
# A reading is served for this share of its interval, so a window asking
# once an interval always gets a fresh one.
SERVE_FOR = 0.9


def bounds(path: str = appconfig.APP_CONFIG,
           schema: str = appconfig.APP_SCHEMA) -> dict[str, MonitorBounds]:
    """Each source's bounds, from config/app.yaml. FALLBACK, logged, if the
    file can't be read or a source's don't hold (min <= default <= max)."""
    try:
        doc = appconfig.load(path, schema)["monitoring"]
    except ConfigError as e:
        log.error("monitoring intervals: %s; the built-in ones apply", e)
        return dict(FALLBACK)
    out = {src: MonitorBounds(**doc[src]) for src in KEYS}
    if not all(b.holds(b.default_ms) for b in out.values()):
        log.error("monitoring intervals: %s isn't min <= default <= max; the built-in ones apply",
                  doc)
        return dict(FALLBACK)
    return out


class MonitoringService:
    """The interval each source is read at. `samplers` are each source's
    shared readings; `load` and `save` the profile."""

    def __init__(self, *, load: Callable[[], tuple[dict, str | None]],
                 update: Callable[[Callable[[dict], dict]], object],
                 samplers: dict[str, list[Sampled]],
                 limits: dict[str, MonitorBounds] | None = None) -> None:
        self._load = load
        self._update = update
        self._samplers = samplers
        self._bounds = limits or bounds()

    def start(self) -> None:
        """Put the saved intervals in force."""
        self._put(self.intervals(self._load()[0]))

    def intervals(self, profile: dict) -> dict[str, int]:
        """The interval in force per source: the saved one, or the default
        if none is saved or it's out of bounds."""
        return {src: profile.get(key) if self._bounds[src].holds(profile.get(key))
                else self._bounds[src].default_ms for src, key in KEYS.items()}

    def status(self, profile: dict) -> dict:
        """What the app shows: each source's interval and its bounds."""
        got = self.intervals(profile)
        return {src: {"ms": got[src], "min_ms": b.min_ms, "max_ms": b.max_ms,
                      "default_ms": b.default_ms} for src, b in self._bounds.items()}

    def set(self, body: dict) -> tuple[dict, int]:
        """Pick the interval of one source or both ({"ec": ms, "kernel": ms});
        saved, and in force at once."""
        picked = {src: body[src] for src in KEYS if src in body}
        if not picked:
            return {"ok": False, "error": f"expected one of {list(KEYS)}"}, 400
        for src, ms in picked.items():
            b = self._bounds[src]
            if not b.holds(ms):
                return {"ok": False, "error": f"{src}: a whole number of ms, "
                                              f"{b.min_ms} to {b.max_ms}"}, 400
        was = self.intervals(self._load()[0])
        chosen = {KEYS[src]: ms for src, ms in picked.items()}
        profile: dict = {}

        def with_chosen(kept: dict) -> dict:
            profile.update(kept, **chosen)
            return profile

        self._update(with_chosen)
        self._put(self.intervals(profile))
        for src, ms in picked.items():
            if ms != was[src]:
                log.info("monitoring: %s read every %d ms (was %d)", src, ms, was[src])
        return {"ok": True, "monitoring": self.status(profile)}, 200

    def _put(self, intervals: dict[str, int]) -> None:
        for src, ms in intervals.items():
            for s in self._samplers.get(src, ()):
                s.set_max_age(ms * SERVE_FOR / 1000)
