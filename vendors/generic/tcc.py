# SPDX-License-Identifier: MIT
"""The CPU's throttle offset in force, as Linux reports it.

On Intel, the intel_tcc_cooling driver registers a thermal cooling device of
type "TCC Offset": its `cur_state` is the offset the CPU holds now, in °C
below its maximum (TjMax), and `max_state` the most it takes. Firmware that
sets the offset itself (a Uniwill EC, through its own byte) shows up here
only once the CPU has taken it, so this is the check that it did.
"""

from __future__ import annotations

import glob
import os

THERMAL = "sys/class/thermal"
TYPE = "TCC Offset"


def _read(path: str) -> str | None:
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read().strip()
    except (OSError, UnicodeDecodeError):
        return None


def applied_offset(root: str = "/") -> int | None:
    """The offset in °C the CPU holds now, or None where Linux doesn't
    report one (no intel_tcc_cooling, or not an Intel CPU)."""
    for d in sorted(glob.glob(os.path.join(root, THERMAL, "cooling_device*"))):
        if _read(os.path.join(d, "type")) != TYPE:
            continue
        state = _read(os.path.join(d, "cur_state"))
        return int(state) if state is not None and state.isdigit() else None
    return None
