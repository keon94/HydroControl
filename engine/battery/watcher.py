# SPDX-License-Identifier: MIT
"""
engine.battery.watcher — Power Saver and battery lighting, on unplug and plug-in.

A subscriber, not a loop: engine.battery.events says when the machine goes
on mains or battery, the events hub when it wakes from sleep and when a
device comes back after, and the API when either setting changes. Each acts
only when (power, its setting) has changed.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from engine.battery import dimming, powersaver, supplies
from engine.battery import events as battery_events
from engine.core import events

log = logging.getLogger("openchassis.battery")

Reply = tuple[dict, int]


def on_battery(ext: bool | None) -> bool | None:
    """On battery, from on external power; None when it can't be told."""
    return None if ext is None else not ext


class PowerWatcher:
    """Power Saver and battery lighting: `light` dims the keyboard and the
    chin bar, `saver` engages Power Saver, `load` and `save` read and keep
    the saved profile, and `hub` says when the machine wakes.

    Power Saver goes first, and lighting sees its effect: while engaged,
    the lights are off whatever battery_lighting says. While engaged it is
    also re-asserted every REASSERT_S, on a timer that runs only then:
    resume and Wi-Fi reconnects reset the low-level levers, and nothing
    announces that they did.

    After waking, the keyboard may still be coming back over USB: the
    lighting is tried at once, again as each USB or HID device appears,
    and a last time RESUME_RETRY_S later.
    """

    REASSERT_S = 60
    RESUME_RETRY_S = 30

    def __init__(self, *, light: dimming.BatteryLighting, saver: powersaver.PowerSaver,
                 load: Callable[[], tuple[dict, str | None]],
                 update: Callable[[Callable[[dict], dict]], object],
                 hub: events.Hub = events.hub) -> None:
        self._light = light
        self._saver_ = saver
        self._load = load
        self._update = update
        self._hub = hub
        self.last: dict = {}
        self.saver_last: dict = {}
        self.error: str | None = None
        self._seen = None
        self._seen_saver = None
        self._kbd_resume_until: float | None = None
        self._timer: threading.Timer | None = None
        self._lock = threading.RLock()

    def start(self) -> None:
        """Subscribe, and reconcile once for the state at start."""
        battery_events.power_source.subscribe(lambda _t: self.reconcile())
        self._hub.on_resume(self.on_resume)
        self._hub.on_uevent(("usb", "hidraw"), self._on_device)
        self._hub.on_start(self.reconcile)

    # -- what the app asks and sets ------------------------------------------

    def status(self) -> dict:
        """Whether anything is listening for unplug and plug-in, and how the
        last try went."""
        return {"running": self._hub.running,
                "error": self.error or self._hub.error,
                "events": self._hub.status()}

    def lighting_status(self) -> dict:
        profile, _ = self._load()
        ext = supplies.on_external_power()
        return {"mode": dimming.mode_of(profile), "modes": list(dimming.MODES),
                "on_battery": on_battery(ext), "watcher": self.status(),
                **self._light.status()}

    def saver_status(self) -> dict:
        profile, _ = self._load()
        ext = on_battery(supplies.on_external_power())
        return {"mode": powersaver.mode_of(profile), "modes": list(powersaver.MODES),
                "on_battery": ext, "wanted": powersaver.wanted(profile, ext),
                **self._saver_.status(), "last": self.saver_last,
                "panel_hz": powersaver.panel_refresh(),
                "panel_hz_target": powersaver.PANEL_HZ,
                "brightness_cap_pct": powersaver.BRIGHTNESS_CAP_PCT,
                "watcher": self.status()}

    def set_lighting(self, mode: str | None) -> Reply:
        """POST /api/battery-lighting: the setting saved and put in force
        now, through Power Saver: while it is engaged the lights stay off
        whatever this says, and it takes effect on release."""
        if mode not in dimming.MODES:
            return {"ok": False, "error": f"mode must be one of {dimming.MODES}"}, 400
        profile = self._saved(dimming.KEY, mode)
        if isinstance(profile, str):
            return {"ok": False, "error": profile}, 500
        ext = supplies.on_external_power()
        try:
            with self._lock:
                res = self._light.reconcile(
                    powersaver.lighting_profile(profile, on_battery(ext)), on_battery(ext))
                self._seen = self.light_key(profile, ext)      # already handled
        except Exception as e:                                  # noqa: BLE001
            return {"ok": False, "error": str(e), **self.lighting_status()}, 200
        return {"ok": True, "result": res, **self.lighting_status()}, 200

    def set_saver(self, mode: str | None) -> Reply:
        """POST /api/power-saver: saved, then through reconcile, lighting
        included: one code path for every transition."""
        if mode not in powersaver.MODES:
            return {"ok": False, "error": f"mode must be one of {powersaver.MODES}"}, 400
        profile = self._saved(powersaver.KEY, mode)
        if isinstance(profile, str):
            return {"ok": False, "error": profile}, 500
        self.reconcile(force=True)
        return {"ok": True, **self.saver_status()}, 200

    def _saved(self, key: str, mode: str) -> dict | str:
        """The profile with `key` set and saved, or why it couldn't be."""
        profile: dict = {}

        def chosen(kept: dict) -> dict:
            profile.update(kept, **{key: mode})
            return profile

        try:
            self._update(chosen)
        except OSError as e:
            return str(e)
        return profile

    # -- the triggers ------------------------------------------------------

    def on_resume(self) -> None:
        with self._lock:
            self._kbd_resume_until = time.monotonic() + self.RESUME_RETRY_S
            self._seen_saver = None          # re-assert Power Saver now
        self.reconcile()
        self._keyboard_after_resume()
        self._after(self.RESUME_RETRY_S, self._keyboard_after_resume)

    def _on_device(self, ev) -> None:
        if self._kbd_resume_until is not None and ev.action in ("add", "bind"):
            self._keyboard_after_resume()

    def _after(self, seconds: float, fn) -> threading.Timer:
        """`fn` on the events worker after `seconds`, so it never runs
        beside a subscriber."""
        hub = self._hub
        t = threading.Timer(seconds, lambda: hub.call(fn))
        t.daemon = True
        t.start()
        return t

    def _arm(self) -> None:
        """The re-assert timer: running while Power Saver is engaged, or
        while the last try failed; stopped otherwise."""
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        if self.saver_last.get("active") or self.error is not None:
            self._timer = self._after(self.REASSERT_S, self._reassert)

    def _reassert(self) -> None:
        with self._lock:
            self._seen_saver = None
            if self.error is not None:
                self._seen = None
        self.reconcile()

    # -- the work ----------------------------------------------------------

    def _keyboard_after_resume(self) -> None:
        with self._lock:
            until = self._kbd_resume_until
            if until is None:
                return
            profile, _ = self._load()
            ext = supplies.on_external_power()
            try:
                r = self._light.resume(powersaver.lighting_profile(profile, on_battery(ext)))
            except Exception as e:                          # noqa: BLE001
                if time.monotonic() >= until:
                    self._kbd_resume_until = None
                    log.warning("battery lighting: gave up on the keyboard after "
                                "resume: %s", e)
                return                                      # USB still settling
            self._kbd_resume_until = None
            log.info("battery lighting: %s", "; ".join(r["actions"]))

    @staticmethod
    def light_key(profile: dict, ext: bool | None) -> tuple:
        lp = powersaver.lighting_profile(profile, on_battery(ext))
        return (ext, dimming.mode_of(lp))

    def _reconcile_saver(self, profile: dict, ext: bool | None) -> None:
        key = (ext, powersaver.mode_of(profile))
        if key == self._seen_saver:
            return
        self._seen_saver = key
        r = self._saver_.reconcile(profile, on_battery(ext))
        if r.get("changed") or not self.saver_last:
            self.saver_last = r
        if r.get("changed"):
            log.info("power saver: %s", "; ".join(r.get("actions") or ["no change"]))
            for e in r.get("errors") or []:
                log.warning("power saver: %s", e)

    def _reconcile_light(self, profile: dict, ext: bool | None) -> None:
        key = self.light_key(profile, ext)
        if key == self._seen:
            return
        self._seen = key
        self.last = self._light.reconcile(
            powersaver.lighting_profile(profile, on_battery(ext)), on_battery(ext))
        if self.last.get("changed"):
            log.info("battery lighting: %s", "; ".join(self.last["actions"]))

    def reconcile(self, force: bool = False) -> None:
        """Bring both in line with the power source and the profile now.
        `force`: even if neither has changed."""
        with self._lock:
            try:
                if force:
                    self._seen = self._seen_saver = None
                profile, _ = self._load()
                ext = supplies.on_external_power()
                self._reconcile_saver(profile, ext)
                self._reconcile_light(profile, ext)
                if self.error is not None:
                    log.info("power watcher: recovered")
                self.error = None
            except (Exception, SystemExit) as e:            # noqa: BLE001
                # SystemExit: an unreadable profile (profile_store.load_profile).
                if str(e) != self.error:
                    log.exception("power watcher: %s (trying again in %d s)",
                                  e, self.REASSERT_S)
                self.error = str(e)
                self._seen = self._seen_saver = None
            self._arm()
