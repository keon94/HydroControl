# SPDX-License-Identifier: MIT
"""A per-key RGB keyboard, through the ite8291r3-ctl library.

Which keyboard, and what it enumerates as, is config/'s (KeyboardSpec): this
opens it by those ids, never by the library's own list, and finds
ite8291r3-ctl, which pipx keeps out of the system sys.path. The protocol is
the library's.

This was kbctrl/kbctrl/hardware.py, the one part of kbctrl HydroControl used;
the TUI, the kbctrld daemon and their services were retired with it.
"""

from __future__ import annotations

import glob as _glob
import os
import sys

from vendors.models import KeyboardSpec

from hydroc.security import trust

# ── where ite8291r3-ctl may be imported from ─────────────────────────────────
# Root imports only from directories root alone can write.
#
# This used to search every home on the machine (/home/*, ~$SUDO_USER, ~) and
# put each one's pipx venv and ~/.local site-packages FIRST on sys.path. The
# daemon runs as root, so anything any account dropped into its own
# ~/.local/lib/python*/site-packages ran as root -- ahead of the standard
# library -- the first time the keyboard was touched. Moving the daemon's code
# to a root-owned tree did not help, because the search itself lived there.
#
# As root the only candidate is now a global pipx install
# (`sudo pipx install --global ite8291r3-ctl`, under $PIPX_GLOBAL_HOME or
# /opt/pipx), and only when every directory up to / and every file in the
# venv's site-packages is root-owned and writable by nobody else. An
# unprivileged run keeps its own home, which is its own code either way, and
# no longer reaches into anyone else's. Paths are appended, never inserted
# first, so they cannot shadow anything already importable.

_VENV_SITE = "venvs/ite8291r3-ctl/lib/python*/site-packages"


def _ite_search_paths(euid: int | None = None) -> list[str]:
    """Extra sys.path entries for ite8291r3-ctl, safe for this process."""
    if (os.geteuid() if euid is None else euid) == 0:
        base = os.environ.get("PIPX_GLOBAL_HOME") or "/opt/pipx"
        return [p for p in sorted(_glob.glob(os.path.join(base, _VENV_SITE)))
                if trust.tree_root_only(p)]
    home = os.path.expanduser("~")
    return (sorted(_glob.glob(os.path.join(home, ".local/share/pipx", _VENV_SITE)))
            + sorted(_glob.glob(os.path.join(home, ".local/lib/python*/site-packages"))))


for _p in _ite_search_paths():
    if _p not in sys.path:
        sys.path.append(_p)

try:
    from ite8291r3_ctl import ite8291r3 as _ite
    HAS_ITE = True
except ImportError:
    HAS_ITE = False

# The library's brightness scale. What the keyboard reads back may be on
# another (battery/dimming.py), so a reading is checked against this.
BRIGHTNESS_MAX = 50

EFFECT_PARAMS: dict[str, list[str]] = {
    "breathing": ["speed", "brightness", "color", "save"],
    "wave":      ["speed", "brightness", "direction", "save"],
    "random":    ["speed", "brightness", "color", "reactive", "save"],
    "rainbow":   ["brightness", "save"],
    "ripple":    ["speed", "brightness", "color", "reactive", "save"],
    "marquee":   ["speed", "brightness", "save"],
    "raindrop":  ["speed", "brightness", "color", "save"],
    "aurora":    ["speed", "brightness", "color", "reactive", "save"],
    "fireworks": ["speed", "brightness", "color", "reactive", "save"],
}

EFFECTS = list(EFFECT_PARAMS.keys())
COLOR_NAMES = ["none", "red", "orange", "yellow", "green", "blue", "teal", "purple", "random"]
DIRECTION_NAMES = ["none", "right", "left", "up", "down"]


def ite_version() -> str:
    """Installed ite8291r3-ctl version, best effort. For diagnostics."""
    try:
        from importlib.metadata import version
        return version("ite8291r3-ctl")
    except Exception:
        return "unknown"


def _ite_handle(dev, out_endpoint):
    """Build the library's device handle across its 0.3 / 0.4 API break.

        0.3   ite8291r3(usb_channel(dev, out_endpoint))
        0.4   ite8291r3(dev, out_endpoint, traffic_callback)   -- usb_channel gone

    A tester on 0.4 hit `module 'ite8291r3_ctl.ite8291r3' has no attribute
    'usb_channel'` because pipx installs whatever is newest and the version was
    never pinned. Detect by capability rather than by version string, so a
    future release that restores or renames things still has a chance.

    traffic_callback is a debug hook; upstream guards it with `if
    self.traffic_callback`, so None is safe.
    """
    if hasattr(_ite, "usb_channel"):
        return _ite.ite8291r3(_ite.usb_channel(dev, out_endpoint))
    try:
        return _ite.ite8291r3(dev, out_endpoint, None)
    except TypeError as e:
        raise RuntimeError(
            f"ite8291r3-ctl {ite_version()} has an API this build does not know "
            f"how to drive ({e}). Known good: 0.3 and 0.4. Please report this "
            f"version." ) from e


def _get_ite_device(spec: KeyboardSpec, loc=None):
    """Open the keyboard by the ids config/ gives it.

    We never call the library's own `get()`. It matches on its PRODUCT_IDS --
    which a keyboard config/ lists need not be in: 0x600B is in no released
    version -- and additionally requires bcdDevice == REV_NUMBER, so on such
    a machine it can only ever fail. Worse, its signature changed in 0.4
    (`get(loc, traffic_callback)`, both required), so calling it is a second
    source of version breakage for no benefit.

    loc: (bus, addr) to target a specific device, or None to find it by id.
    """
    import usb.core, usb.util  # type: ignore

    if loc:
        bus, addr = loc
        dev = usb.core.find(bus=bus, address=addr)
        where = f"bus {bus} address {addr}"
    else:
        ids = {(u.vendor, u.product) for u in spec.usb}
        dev = usb.core.find(custom_match=lambda d: (d.idVendor, d.idProduct) in ids)
        where = " or ".join(str(u) for u in spec.usb)

    if not dev:
        raise FileNotFoundError(
            f"keyboard ({where}) not found on the USB bus. Check: lsusb")
    if dev.is_kernel_driver_active(1):
        dev.detach_kernel_driver(1)
    cfg = dev.get_active_configuration()
    out_endpoint = usb.util.find_descriptor(
        cfg[(1, 0)],
        custom_match=lambda e: (
            usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_OUT
        ),
    )
    return _ite_handle(dev, out_endpoint)


class Keyboard:
    """Wraps the library's handle; every call is safe while disconnected."""

    def __init__(self, spec: KeyboardSpec | None, loc=None):
        self.spec = spec
        self.handle = None
        self.error: str | None = None
        self._try_connect(loc)

    def _try_connect(self, loc=None):
        if self.spec is None:
            self.error = "this machine has no keyboard lighting in config/"
            return
        if not HAS_ITE:
            self.error = "ite8291r3_ctl not installed"
            return
        try:
            self.handle = _get_ite_device(self.spec, loc)
        except Exception as e:
            self.error = str(e)

    def connected(self) -> bool:
        return self.handle is not None

    def get_brightness(self) -> int:
        if self.handle:
            try:
                return self.handle.get_brightness()
            except Exception:
                pass
        return 25

    def set_brightness(self, value: int) -> None:
        if self.handle:
            self.handle.set_brightness(max(0, min(BRIGHTNESS_MAX, value)))

    def set_effect(self, name: str, speed=5, brightness=25,
                   color_idx=8, direction_idx=1, reactive=False, save=False) -> None:
        if not self.handle:
            return
        eff_cls = _ite.effects.get(name)
        if not eff_cls:
            raise ValueError(f"Unknown effect: {name}")
        params = EFFECT_PARAMS.get(name, [])
        kwargs: dict = {}
        if "speed"      in params: kwargs["speed"]      = speed
        if "brightness" in params: kwargs["brightness"]  = brightness
        if "color"      in params: kwargs["color"]       = color_idx
        if "direction"  in params: kwargs["direction"]   = direction_idx
        if "reactive"   in params: kwargs["reactive"]    = 1 if reactive else 0
        if "save"       in params: kwargs["save"]        = 1 if save else 0
        self.handle.set_effect(eff_cls(**kwargs))

    def apply_per_key(self, key_colors: dict, brightness: int | None = None,
                      save: bool = False) -> None:
        if not self.handle:
            return
        if brightness is not None:
            self.handle.set_brightness(brightness)
        self.handle.set_key_colors(key_colors, save=save)

    def turn_off(self) -> None:
        if self.handle:
            self.handle.turn_off()

    def restore_palette(self) -> None:
        if self.handle:
            self.handle.restore_default_palette()
