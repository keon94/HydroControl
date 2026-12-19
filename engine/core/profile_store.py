# SPDX-License-Identifier: MIT
"""
engine.core.profile_store — the saved profile: what it holds until the
user sets anything, and ProfileStore, which reads, writes and changes it
over any Section (engine.storage).

open_profile_store() is the one the service, the command line and the
apply at boot share: the "profile" section of the machine's store. Given a
path (the command line's --profile), a JSON file stands in for it.
"""

from __future__ import annotations

from collections.abc import Callable

from engine.storage import stores
from engine.storage.base import Section, StoreError
from engine.storage.jsonfile import JsonFileSection

SECTION = "profile"
DEFAULTS = "(built-in defaults)"

DEFAULT_PROFILE = {
    # One of the machine's own performance modes (its `modes`), which hands
    # it its own power limits, fan curve and LED colour. None leaves it be.
    "native_mode": None,
    # CPU power, the CPU's temperature limit, GPU power, the fan curves and
    # the CPU's frequency range, each the system's (True) until the user
    # takes it, on a machine that offers it. While True nothing of it is
    # written, so other software can drive it. The user's values sit beside
    # it (cpu_power_w, cpu_temp_offset_c, gpu_ctgp_offset, fan_curve_cpu and
    # fan_curve_gpu, cpu_freq_mhz), kept for the next time the switch goes off.
    "cpu_power_system": True,
    "cpu_temp_limit_system": True,
    "gpu_power_system": True,
    "fan_curve_system": True,
    "cpu_freq_system": True,
    # The CPU's and the GPU's tools (engine/performance/tools.py): off
    # (True) until the user adds one; their list of {name, args} sits beside it.
    "cpu_tools_system": True,
    "gpu_tools_system": True,
    # The machine's settings -- charge mode (a `charge_modes` id), charge
    # limit (percent), and its toggles by id -- are absent until the user
    # sets one: what a machine has is its own, and an absent key leaves the
    # hardware as it is.
    # Lock keys on the built-in keyboard: True / False, or None to leave them
    # to the desktop. Not EC state and never drift -- see engine/keyboard/lockkeys.py.
    "numlock_default": None,
    "capslock_default": None,
    # "keep" | "dim" | "off": keyboard and lightbar while unplugged. Applied by
    # openchassis-server on unplug, undone on plug-in -- see engine/battery/dimming.py.
    "battery_lighting": "keep",
    # "auto" | "on" | "off": the measured power-saving levers, engaged on unplug
    # by openchassis-server -- see engine/battery/powersaver.py. While engaged the lights
    # are off whatever battery_lighting says.
    "power_saver": "auto",
    # Lightbar. Volatile like the EC -- restored by `apply`, not by the bar.
    "lightbar_mode": "static",
    "lightbar_color": "#8CBF73",
    "lightbar_brightness": 100,
    "lightbar_speed": 5,
}


class ProfileStore:
    """The saved profile, kept in a Section: the defaults until anything is
    kept there."""

    def __init__(self, section: Section) -> None:
        self._section = section

    @property
    def where(self) -> str:
        return self._section.where

    def load(self) -> tuple[dict, str]:
        """The profile and where it came from. SystemExit if it is there
        but can't be read."""
        try:
            profile = self._section.read()
        except StoreError as e:
            raise SystemExit(str(e))
        if not profile:
            return dict(DEFAULT_PROFILE), DEFAULTS
        return profile, self.where

    def save(self, profile: dict) -> str:
        """Keep `profile` whole. Returns where. OSError if it can't be."""
        return self._section.write(profile)

    def update(self, change: Callable[[dict], dict]) -> str:
        """Change the profile in one step: `change` is handed it (the
        defaults if nothing is kept) and what it returns is kept, with
        nothing else writing in between. Returns where. OSError if it
        can't be kept."""
        self._section.update(lambda old: change(old or dict(DEFAULT_PROFILE)))
        return self.where


def open_profile_store(path: str | None = None) -> ProfileStore:
    """The saved profile; the JSON file at `path` instead, if given."""
    if path:
        return ProfileStore(JsonFileSection(path))
    return ProfileStore(stores.open_machine_section(SECTION))
