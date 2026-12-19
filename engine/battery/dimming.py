# SPDX-License-Identifier: MIT
"""
engine.battery.dimming — dim or switch off the keyboard and lightbar on battery.

    battery_lighting: "keep" | "dim" | "off"      (profile key, default "keep")

Unplugging applies it; plugging back in restores what was there. Runs inside
openchassis-server, because the keyboard is a libusb device with one owner per
process and the transition needs something that is always listening. `cli
apply` honours it for the lightbar only, at boot and resume: the bar is
fire-and-forget hidraw, and without that a boot on battery would light it
from the saved profile before the server got a say.

Keyboard: only its brightness is touched (ITE command 0x09, `09 02 <level>`),
never the effect or colours, and 0x09 carries no save byte -- the flash write
lives in byte 7 of the 08h/14h/1Ah packets -- so unplugging all day writes no
flash (tests/machines/test_no_flash_writes.py). The level before dimming is kept in
/run, and is restored on AC only if the keyboard still reads what we set: a
brightness the user picked on battery is new intent, not ours to undo.

Lightbar: volatile and write-only, so there is nothing to read back. Off sends
off; dim re-sends the saved profile at reduced brightness; AC re-sends the
saved profile as is.

Measured on the development machine, idle on battery (2026-10-06), but the
figures were not recorded with it. tools/power_saver_probe.py cannot price the
lights either -- openchassis-server owns the keyboard -- so the saving is unquantified
in this repository (CHANGELOG 0.9.6).
"""

from __future__ import annotations

import json
import os

from engine.storage import files
from engine.lighting.keyboard import BRIGHTNESS_MAX as KEYBOARD_MAX

MODES = ("keep", "dim", "off")
KEY = "battery_lighting"
DIM_KEYBOARD = 10          # of KEYBOARD_MAX
DIM_LIGHTBAR = 20              # percent
FALLBACK_KEYBOARD = 25
STATE_PATH = "/run/openchassis/battery-lighting.json"


def mode_of(profile: dict) -> str:
    m = profile.get(KEY, "keep")
    return m if m in MODES else "keep"


def lightbar_override(profile: dict, on_battery: bool) -> dict | None:
    """What the lightbar should run instead of the saved profile, or None."""
    m = mode_of(profile)
    if not on_battery or m == "keep":
        return None
    if m == "off":
        return {"lightbar_mode": "off"}
    return {"lightbar_brightness": min(int(profile.get("lightbar_brightness", 100)), DIM_LIGHTBAR)}


class BatteryLighting:
    """Applies and undoes the battery setting. Hardware access is injected:

    kbd_get()    -> int | None   current keyboard brightness, None if absent
    kbd_set(n)   -> None
    lightbar(profile)-> dict          re-send lightbar intent from a profile dict

    The keyboard's brightness readback is not trusted outside 0..KEYBOARD_MAX.
    On the development machine it read 100 against a settable range of
    0..50 -- another scale or another field, not established. A reading out of range is treated as unknown, and the level
    restored is the one last applied through OpenChassis
    (`profile["kb_brightness"]`), else FALLBACK_KEYBOARD.
    """

    def __init__(self, kbd_get, kbd_set, lightbar, state_path: str = STATE_PATH):
        self.kbd_get = kbd_get
        self.kbd_set = kbd_set
        self.lightbar = lightbar
        self.state_path = state_path

    @staticmethod
    def _valid(v) -> bool:
        return isinstance(v, int) and 0 <= v <= KEYBOARD_MAX

    @staticmethod
    def _fallback(profile: dict) -> int:
        v = profile.get("kb_brightness")
        return v if isinstance(v, int) and 0 <= v <= KEYBOARD_MAX else FALLBACK_KEYBOARD

    def _load(self) -> dict:
        try:
            with open(self.state_path) as fh:
                st = json.load(fh)
            return st if isinstance(st, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save(self, st: dict | None) -> None:
        if st is None:
            try:
                os.unlink(self.state_path)
            except OSError:
                pass
            return
        files.write_json(self.state_path, st, indent=None)

    def status(self) -> dict:
        st = self._load()
        return {"applied": st.get("mode"), "keyboard_saved": st.get("kbd_saved")}

    def resume(self, profile: dict) -> dict:
        """Re-send the keyboard level after a system sleep.

        The keyboard comes back from sleep dark: nothing in the host resends
        its lighting, and kbctrl's daemon -- whose sleep hook used to -- is no
        longer running. The lightbar is handled by `cli apply` at resume; the
        keyboard cannot be, because openchassis-server owns it.

        The level is whatever it should be now: battery lighting's own, if it
        is applied (Power Saver's lights-off included), else the last level
        applied through OpenChassis. Raises if the write fails, so the caller
        can retry while USB settles.
        """
        st = self._load()
        level = st.get("kbd_set") if st.get("mode") else self._fallback(profile)
        raw = self.kbd_get()
        if raw is None:
            raise OSError("keyboard not connected yet after resume")
        if not self._valid(level):
            return {"changed": False,
                    "actions": [f"keyboard read {raw} after resume; nothing to re-send"]}
        self.kbd_set(level)
        return {"changed": True,
                "actions": [f"keyboard read {raw} after resume; re-sent {level}"]}

    def reconcile(self, profile: dict, on_battery: bool | None) -> dict:
        """Bring the lights in line with (profile, power). Idempotent."""
        if on_battery is None:
            return {"changed": False, "reason": "power state unreadable"}
        mode = mode_of(profile)
        st = self._load()
        active = st.get("mode")
        want = mode if (on_battery and mode != "keep") else None
        if want == active:
            return {"changed": False, "mode": active}

        actions = []
        # Leaving a battery mode: give back what was there.
        if active and not want:
            raw = self.kbd_get()
            cur = raw if self._valid(raw) else None
            saved = st.get("kbd_saved")
            if not self._valid(saved):
                saved = self._fallback(profile)
            if raw is not None and (cur is None or cur == st.get("kbd_set")):
                self.kbd_set(saved)
                actions.append(f"keyboard {cur} -> {saved}")
            elif cur is not None:
                actions.append(f"keyboard left at {cur} (changed on battery)")
            self.lightbar(profile)
            actions.append("lightbar: saved profile")
            self._save(None)
            return {"changed": True, "mode": None, "actions": actions}

        # Entering (or switching between) battery modes.
        if active:
            saved = st.get("kbd_saved")
        else:
            raw = self.kbd_get()
            saved = raw if self._valid(raw) else (None if raw is None else self._fallback(profile))
        target = None
        if saved is not None:
            target = 0 if want == "off" else min(saved, DIM_KEYBOARD)
            self.kbd_set(target)
            actions.append(f"keyboard {saved} -> {target}")
        self.lightbar({**profile, **lightbar_override(profile, True)})
        actions.append(f"lightbar: {want}")
        self._save({"mode": want, "kbd_saved": saved, "kbd_set": target})
        return {"changed": True, "mode": want, "actions": actions}
