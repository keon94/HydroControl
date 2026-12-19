# SPDX-License-Identifier: MIT
"""
engine.lighting.rgb — bridge from the UI's visual key IDs to the RGB devices.

Two separate devices, neither reachable through the EC, and both this
machine's as config/ gives them (machine.peripherals()):

    keyboard   per-key RGB, through engine.lighting.keyboard
    lightbar   one colour, through its LightbarAdapter

The UI addresses keys by *visual* position (`m3_7` = row 3, 8th main key). The
hardware addresses them by *matrix* coordinate, a different space entirely:
the keyboard's layout in config/ maps one to the other.
"""

from __future__ import annotations

import os

from vendors.models import KeyboardLayout

from engine.core import machine


def key_id_to_matrix(key_id: str, layout: KeyboardLayout) -> tuple[int, int] | None:
    """'m3_7' / 'p0_2' / 'f5'  ->  (matrix_row, matrix_col)."""
    try:
        if key_id.startswith("f"):
            row = layout.function_row
            return (row.matrix_row, row.columns[int(key_id[1:])])
        kind, rest = key_id[0], key_id[1:]
        vrow_s, idx_s = rest.split("_")
        idx = int(idx_s)
        row = layout.rows[int(vrow_s)]
        seq = idx if kind == "m" else row.main + idx
        return (row.matrix_row, row.columns[seq])
    except (ValueError, IndexError):
        return None


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


# --- keyboard ------------------------------------------------------------

_kbd = None


def _keyboard(retry: bool = True):
    """The keyboard handle, reconnecting if the last attempt failed.

    A failed connect must not be cached forever: the daemon starts at boot and
    a driver built during early USB enumeration would report "not connected"
    until the service was restarted, long after the device was ready.
    """
    global _kbd
    from engine.lighting.keyboard import Keyboard
    if _kbd is None or (retry and not _kbd.connected()):
        _kbd = Keyboard(machine.peripherals().keyboard)
    return _kbd


def keyboard_available() -> tuple[bool, str]:
    if machine.peripherals().keyboard is None:
        return False, "this machine has no keyboard lighting in config/"
    try:
        from engine.lighting import keyboard as h
    except ImportError as e:
        return False, f"engine.lighting.keyboard not importable: {e}"
    if not h.HAS_ITE:
        return False, ("ite8291r3_ctl not importable. The daemon runs as root and "
                       "only loads it from a root-owned install:  "
                       "sudo pipx install --global ite8291r3-ctl")
    ver = h.ite_version()
    try:
        kbd = _keyboard()
        if kbd.connected():
            return True, f"ite8291r3-ctl {ver}"
        # Report the actual reason, and the library version with it. The
        # library's API changed between 0.3 and 0.4 and pipx installs whatever
        # is newest, so "which version" is the first question every time.
        err = kbd.error or "keyboard not connected"
        # A permission error from an unprivileged caller is expected, not a
        # fault. Saying "unavailable" here is how someone ends up reinstalling
        # a library that was never the problem.
        if os.geteuid() != 0 and ("denied" in err.lower() or "permission" in err.lower()):
            return False, (f"needs root to open the USB device -- the daemon "
                           f"runs as root, so this is expected here "
                           f"(ite8291r3-ctl {ver})")
        return False, f"{err} (ite8291r3-ctl {ver})"
    except Exception as e:
        return False, f"{e} (ite8291r3-ctl {ver})"


def correct_rgb(rgb: tuple[int, int, int]) -> tuple[int, int, int]:
    """The keyboard's white balance for an exact colour, or the colour as-is
    (config/'s `white_balance`: hand-tuned per colour, never interpolated)."""
    spec = machine.peripherals().keyboard
    table = spec.white_balance if spec is not None else {}
    return table.get(tuple(rgb), tuple(rgb))


def apply_per_key(colors: dict[str, str], brightness: int | None = None,
                  save: bool = False, correct: bool = False) -> dict:
    """colors: {visual_key_id: '#RRGGBB'}"""
    spec = machine.peripherals().keyboard
    if spec is None:
        return {"ok": False, "error": "this machine has no keyboard lighting in config/",
                "keys": 0}
    mapped, unmapped = {}, []
    for kid, hexcol in colors.items():
        pos = key_id_to_matrix(kid, spec.layout)
        if pos is None:
            unmapped.append(kid)
            continue
        rgb = hex_to_rgb(hexcol)
        mapped[pos] = correct_rgb(rgb) if correct else tuple(rgb)
    try:
        _keyboard().apply_per_key(mapped, brightness=brightness, save=save)
    except Exception as e:
        return {"ok": False, "error": str(e), "keys": len(mapped)}
    return {"ok": True, "keys": len(mapped), "unmapped": unmapped,
            "saved": save, "corrected": correct}


# The effects the keyboard can run in reactive mode. Reacting also needs the
# EC to forward key presses to the keyboard, which is the machine's business:
# no machine's class offers that yet (the rgb_reactive capability), so the
# flag reaches the keyboard and the reaction may not.
REACTIVE_EFFECTS = frozenset({"random", "ripple", "aurora", "fireworks"})


def apply_effect(name: str, speed: int = 5, brightness: int = 25,
                 color_idx: int = 8, direction_idx: int = 1,
                 save: bool = False, reactive: bool = False) -> dict:
    """Apply a keyboard effect."""
    want = bool(reactive) and name in REACTIVE_EFFECTS
    try:
        _keyboard().set_effect(name, speed=speed, brightness=brightness,
                               color_idx=color_idx, direction_idx=direction_idx,
                               save=save, reactive=want)
    except Exception as e:
        return {"ok": False, "error": str(e)}

    out = {"ok": True, "effect": name, "reactive": want}
    if reactive and not want:
        out["note"] = (f"{name} has no reactive mode; "
                       f"supported: {sorted(REACTIVE_EFFECTS)}")
    return out


def turn_off() -> dict:
    """The keyboard dark: its lights off, whatever effect or colours it had."""
    try:
        _keyboard().turn_off()
    except Exception as e:
        return {"ok": False, "error": str(e)}
    return {"ok": True}


def keyboard_brightness() -> int | None:
    """Current keyboard brightness, or None if it cannot be read.

    Not HardwareDriver.get_brightness(): that answers 25 when the device is
    missing, and a battery-saving restore would then "restore" a level the
    keyboard never had.
    """
    try:
        kbd = _keyboard()
        if not kbd.connected():
            return None
        return int(kbd.handle.get_brightness())
    except Exception:
        return None


def set_brightness(value: int) -> dict:
    from engine.lighting.keyboard import BRIGHTNESS_MAX
    try:
        _keyboard().set_brightness(max(0, min(BRIGHTNESS_MAX, int(value))))
    except Exception as e:
        return {"ok": False, "error": str(e)}
    return {"ok": True, "brightness": value}


# --- lightbar ------------------------------------------------------------

def lightbar_available() -> tuple[bool, str]:
    bar = machine.peripherals().lightbar
    if bar is None:
        return False, "this machine has no light bar in config/"
    return (True, "") if bar.present() else (False, f"{bar} not found")


# Lightbar settings that belong in the saved profile. The bar is volatile like
# the EC -- it comes up dark after a power cycle and reports nothing back, so
# there is no drift to detect, only intent to re-send. read_state() must never
# claim to know these; drift() drops keys the hardware does not report, which is
# what keeps them out.
LIGHTBAR_KEYS = ("lightbar_mode", "lightbar_color", "lightbar_brightness", "lightbar_speed")

LIGHTBAR_DEFAULTS = {
    "lightbar_mode": "static",
    "lightbar_color": "#8CBF73",
    "lightbar_brightness": 100,
    "lightbar_speed": 5,
}


def effect_params() -> dict:
    """Which parameters each keyboard effect actually accepts.

    Served to the UI so it can hide controls an effect ignores, from the one
    table that decides it -- rather than a second copy in JavaScript that drifts
    out of step (see the effect-colour indices, which did exactly that).
    """
    try:
        from engine.lighting import keyboard as h
        return dict(h.EFFECT_PARAMS)
    except ImportError:
        return {}


def apply_lightbar_profile(profile: dict) -> dict:
    """Re-send saved lightbar intent. Used at boot and after resume."""
    settings = {k: profile.get(k, LIGHTBAR_DEFAULTS[k]) for k in LIGHTBAR_KEYS}
    ok, why = lightbar_available()
    if not ok:
        return {"ok": False, "error": why, "skipped": True}
    return lightbar(settings["lightbar_mode"],
                   hexcol=settings["lightbar_color"],
                   brightness=int(settings["lightbar_brightness"]),
                   speed=int(settings["lightbar_speed"]))


def lightbar(mode: str, hexcol: str = "#8CBF73", brightness: int = 100,
            speed: int = 5, direction: int = 0) -> dict:
    """Run a lightbar mode. Unknown modes are refused rather than substituted.

    Silently falling back to static for an unimplemented mode is worse than
    failing: the bar changes colour, so the request looks like it worked, and
    the mode that did nothing is indistinguishable from the one that did.
    """
    bar = machine.peripherals().lightbar
    if bar is None:
        return {"ok": False, "mode": mode, "error": "this machine has no light bar in config/"}
    try:
        if mode == "off":
            err = bar.off()
        elif mode in bar.modes():
            err = bar.effect(mode, speed=speed, brightness=brightness,
                             rgb=hex_to_rgb(hexcol), direction=direction)
        else:
            return {"ok": False, "mode": mode,
                    "error": f"unknown lightbar mode {mode!r}"}
        return {"ok": not err, "error": err, "mode": mode}
    except Exception as e:
        return {"ok": False, "error": str(e), "mode": mode}
