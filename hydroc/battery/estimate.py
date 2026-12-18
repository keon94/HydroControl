# SPDX-License-Identifier: MIT
"""
hydroc.battery.estimate — the battery's charge and rate between the EC's
reports.

The EC can report the charge in coarse steps: on the HYDROC-16 G2 it's
whole percent of the full charge (64 mAh), and at 2 A a step comes about
two minutes after the last, while the current it reports holds still. So
each step it reports is taken as a sample of the rate: the step over the
time since the step before. The samples' exponential moving average, over
up to `ema_samples` of them (config/app.yaml battery_estimate), is the
rate; the charge is the last one reported, carried forward at that rate,
and never more than a step from it. How many is the user's (Settings,
Charge Estimation Samples; ChargeSamples below), within config/app.yaml's
bounds.

Until two steps have been seen in one direction (at start, and after the
battery turns from charging to discharging or back) the rate is the EC's
own current. The time of the first step seen is when it was seen, not
when it happened, so it starts no sample. A gap in the reads (nobody
asking) costs nothing: a sample is the change over the time it took.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from hydroc.battery.models import ChargeEstimate, SampleBounds
from hydroc.core import appconfig
from vendors.loader import ConfigError

log = logging.getLogger("hydroc.battery")

FALLBACK = SampleBounds(min=1, max=50, default=5)
PROFILE_KEY = "charge_ema_samples"
SIGN = {"Charging": 1, "Discharging": -1}        # the battery's status: the rate's sign
SECONDS_PER_HOUR = 3600


def bounds(path: str = appconfig.APP_CONFIG, schema: str = appconfig.APP_SCHEMA) -> SampleBounds:
    """How many steps the rate can be averaged over, from config/app.yaml.
    FALLBACK, logged, if the file can't be read or they don't hold."""
    try:
        b = SampleBounds(**appconfig.load(path, schema)["battery_estimate"]["ema_samples"])
    except (ConfigError, KeyError) as e:
        log.error("battery estimate: %s; the built-in bounds apply", e)
        return FALLBACK
    if not b.holds(b.default):
        log.error("battery estimate: %s isn't min <= default <= max; the built-in bounds apply", b)
        return FALLBACK
    return b


class ChargeEstimator:
    """Fed each EC reading (observe); answers the estimate for now. Safe to
    feed from several threads: every window's reads go through it."""

    def __init__(self, *, samples: int, clock: Callable[[], float] = time.monotonic) -> None:
        self._max = samples
        self._clock = clock
        self._lock = threading.Lock()
        self._reset(None)

    def set_samples(self, samples: int) -> None:
        """Average over up to `samples` from now on: the average so far is
        kept, and weighs as if from no more than that many."""
        with self._lock:
            self._max = samples
            self._count = min(self._count, samples)

    def observe(self, tel: dict) -> ChargeEstimate:
        """The estimate now, given the EC's latest reading `tel`."""
        charge, sign = tel.get("charge_now_mah"), SIGN.get(tel.get("status"), 0)
        if charge is None:
            return ChargeEstimate()
        with self._lock:
            now = self._clock()
            if sign != self._sign:
                self._reset(sign)
            if self._charge is None:
                self._charge, self._at = charge, now
            elif charge != self._charge:
                self._step(charge, now)
            ec_rate = sign * (tel.get("current_ma") or 0)
            rate = self._ema if self._count else ec_rate
            return ChargeEstimate(charge_mah=self._carry(rate, now, tel.get("charge_full_mah")),
                                  rate_ma=rate if sign else 0.0, samples=self._count)

    def _reset(self, sign: int | None) -> None:
        """Forget the samples: the battery turned, or nothing's been seen."""
        self._sign = sign
        self._charge: float | None = None
        self._at = 0.0
        self._stepped = False            # whether _at is when a step was seen, not just the first read
        self._step_size = 0.0
        self._ema = 0.0
        self._count = 0

    def _step(self, charge: float, now: float) -> None:
        """A step reported: a sample of the rate, if the last was a step too."""
        delta, hours = charge - self._charge, (now - self._at) / SECONDS_PER_HOUR
        if self._stepped and hours > 0:
            sample = delta / hours
            self._count = min(self._count + 1, self._max)
            alpha = 2 / (self._count + 1)         # the first sample is the average, then EMA
            self._ema = sample if self._count == 1 else self._ema + alpha * (sample - self._ema)
        self._step_size = abs(delta)
        self._charge, self._at, self._stepped = charge, now, True

    def _carry(self, rate: float, now: float, full: float | None) -> float:
        """The last charge reported, carried forward at `rate`: no further
        than a step from it (once a step's been seen), nor past empty or full."""
        est = self._charge + rate * (now - self._at) / SECONDS_PER_HOUR
        if self._step_size:
            est = min(max(est, self._charge - self._step_size), self._charge + self._step_size)
        return min(max(est, 0.0), full) if full else max(est, 0.0)


class ChargeSamples:
    """The setting: how many steps the estimator averages over, the
    profile's (PROFILE_KEY) within `limits`, else the default."""

    def __init__(self, *, estimator: ChargeEstimator, load: Callable[[], tuple[dict, str | None]],
                 update: Callable[[Callable[[dict], dict]], object],
                 limits: SampleBounds | None = None) -> None:
        self._estimator = estimator
        self._load = load
        self._update = update
        self._bounds = limits or bounds()

    def start(self) -> None:
        """Put the saved number in force."""
        self._estimator.set_samples(self.samples(self._load()[0]))

    def samples(self, profile: dict) -> int:
        n = profile.get(PROFILE_KEY)
        return n if self._bounds.holds(n) else self._bounds.default

    def status(self, profile: dict) -> dict:
        """What the app shows: the number in force and its bounds."""
        b = self._bounds
        return {"samples": self.samples(profile), "min": b.min, "max": b.max, "default": b.default}

    def set(self, body: dict) -> tuple[dict, int]:
        """Pick the number ({"samples": n}); saved, and in force at once."""
        n, b = body.get("samples"), self._bounds
        if not b.holds(n):
            return {"ok": False, "error": f"samples: a whole number, {b.min} to {b.max}"}, 400
        was = self.samples(self._load()[0])
        self._update(lambda kept: {**kept, PROFILE_KEY: n})
        profile = {PROFILE_KEY: n}             # all status() reads
        self._estimator.set_samples(n)
        if n != was:
            log.info("battery estimate: averaged over %d steps (was %d)", n, was)
        return {"ok": True, "charge_estimate": self.status(profile)}, 200
