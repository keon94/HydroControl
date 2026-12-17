# SPDX-License-Identifier: MIT
"""The battery's records."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ChargeEstimate:
    """The battery's charge now and its rate, carried forward between the
    EC's reports (hydroc/battery/estimate.py). The rate is signed: + into
    the battery, − out of it, in mA (mAh an hour). `samples`: how many of
    the EC's steps it's averaged from; 0 while it's the EC's own current."""
    charge_mah: float | None = None
    rate_ma: float | None = None
    samples: int = 0

    def telemetry(self) -> dict:
        """As /api/telemetry serves it."""
        return {"est_charge_mah": self.charge_mah, "est_rate_ma": self.rate_ma,
                "est_samples": self.samples}
