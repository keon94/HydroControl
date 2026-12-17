# SPDX-License-Identifier: MIT
"""
hydroc.core.profile_store — the saved profile: where it's kept, what it
holds until the user sets anything, and reading and writing it whole.

The daemon, the command line and the apply at boot all read the one file;
the first of PROFILE_PATHS that exists.
"""

from __future__ import annotations

import json
import os

from hydroc.core import files

PROFILE_PATHS = ["/etc/hydroc/profile.json",
                 os.path.expanduser("~/.config/hydroc/profile.json")]

DEFAULT_PROFILE = {
    # One of the machine's own performance modes (its `modes`), which hands
    # it its own power limits, fan curve and LED colour. None leaves it be.
    # `Hardware.apply` drops the custom keys when a native mode is set.
    "native_mode": None,
    # CPU power, GPU power, the fan curves and the CPU's frequency range,
    # each the system's (True) until the user takes it, on a machine that
    # offers it. While True nothing of it is written, so other software can
    # drive it. The user's values sit beside it (cpu_power_w,
    # gpu_ctgp_offset, fan_curve_cpu and fan_curve_gpu, cpu_freq_mhz), kept
    # for the next time the switch goes off.
    "cpu_power_system": True,
    "gpu_power_system": True,
    "fan_curve_system": True,
    "cpu_freq_system": True,
    # The CPU's and the GPU's tools (hydroc/performance/tools.py): off
    # (True) until the user adds one; their list of {name, args} sits beside it.
    "cpu_tools_system": True,
    "gpu_tools_system": True,
    # The machine's settings -- charge mode (a `charge_modes` id), charge
    # limit (percent), and its toggles by id -- are absent until the user
    # sets one: what a machine has is its own, and an absent key leaves the
    # hardware as it is.
    # Lock keys on the built-in keyboard: True / False, or None to leave them
    # to the desktop. Not EC state and never drift -- see hydroc/keyboard/lockkeys.py.
    "numlock_default": None,
    "capslock_default": None,
    # "keep" | "dim" | "off": keyboard and chin bar while unplugged. Applied by
    # hydroc-server on unplug, undone on plug-in -- see hydroc/battery/dimming.py.
    "battery_lighting": "keep",
    # "auto" | "on" | "off": the measured power-saving levers, engaged on unplug
    # by hydroc-server -- see hydroc/battery/powersaver.py. While engaged the lights
    # are off whatever battery_lighting says.
    "power_saver": "auto",
    # Chin bar. Volatile like the EC -- restored by `apply`, not by the bar.
    "chin_mode": "static",
    "chin_color": "#8CBF73",
    "chin_brightness": 100,
    "chin_speed": 5,
}


# Settings that were renamed. A profile written before the rename keeps the old
# key, and because nothing writes the old key back it becomes permanent phantom
# drift: the UI reports a difference no action can resolve.
LEGACY_KEYS = {"cpu_power_limit": "cpu_pl1"}


def migrate_profile(profile: dict) -> tuple[dict, bool]:
    """Fold renamed keys into their replacements. Returns (profile, changed)."""
    changed = False
    for old, new in LEGACY_KEYS.items():
        if old not in profile:
            continue
        if new not in profile and profile[old] is not None:
            profile[new] = profile[old]
        del profile[old]
        changed = True
    return profile, changed


def load_profile(path: str | None = None) -> tuple[dict, str]:
    """The profile at `path`, else the first of PROFILE_PATHS that exists,
    with renamed keys folded in (and the file healed); the built-in
    defaults if there is none. Returns (profile, where it came from).
    SystemExit if a file is there but can't be read."""
    for p in ([path] if path else PROFILE_PATHS):
        if p and os.path.exists(p):
            try:
                with open(p) as fh:
                    profile = json.load(fh)
            except (OSError, ValueError) as e:
                raise SystemExit(f"{p}: {e}")
            profile, changed = migrate_profile(profile)
            if changed:
                try:
                    save_profile(profile, p)     # heal the file in place
                except OSError:
                    pass                          # in-memory migration still applies
            return profile, p
    return dict(DEFAULT_PROFILE), "(built-in defaults)"


def save_profile(profile: dict, path: str | None = None) -> str:
    """Persist the profile, whole or not at all: a reader at the same moment
    (an open window polling while a power change saves) finds the old file
    or the new one. Returns the path written."""
    return files.write_json(path or PROFILE_PATHS[0], profile)
