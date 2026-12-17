# SPDX-License-Identifier: MIT
"""
hydroc.server — local HTTP bridge between the UI and the hardware.

The UI is unprivileged HTML; EC access needs root. Rather than give the browser
privileges, this small server runs as root, binds to loopback only, and exposes
a narrow JSON surface:

    GET  /api/status      what is available (driver, hwmon, EC)
    GET  /api/telemetry   live readings, ~1 Hz; ?gpu=1 adds the GPU's (never wakes it)
    GET  /api/state       actual hardware state + drift vs saved profile
    GET  /api/power       CPU and GPU power: limits, and whether they're the system's
    GET  /api/fan         fan curves: limits, named profiles, and the curves in force
    GET  /api/presets     the presets by mode, each mode's active one, and the one applied
    POST /api/preset      put a preset in force; it becomes its mode's active one
    POST /api/presets/{save,rename,delete,activate}    the user's presets; a mode's active one
    POST /api/presets/on-power   {source: "ac"|"battery", id|null}: the preset a change to it applies
    POST /api/fan/profiles/{save,delete}      the user's named fan curves, per cooling
    POST /api/fan/profiles/choose  {name, cooling}: the profile for a cooling, not written
    POST /api/fan/profiles/apply   {name}: put a fan profile's curves for the cooling in force
    POST /api/apply       reconcile hardware to a settings dict
    POST /api/profile     persist the saved profile

Every POST needs the X-HydroControl-Token header (hydroc/security/apitoken.py): loopback
is shared by every process on the machine, and only root and the user at the
keyboard can read the token.

Deliberately no external dependencies -- stdlib only, so it runs anywhere the
rest of the tooling does.

    sudo python3 -m hydroc.server            # http://127.0.0.1:8781
    sudo python3 -m hydroc.server --verbose  # and every request, at debug

It logs what it is and what it does (hydroc/support/logs.py): the build and
the machine at start, every change a write makes or fails to make, refused
requests and why, and a traceback for anything that breaks. Installed, that
is `journalctl -u hydroc-server`.
"""

from __future__ import annotations

import dataclasses
import errno
import hashlib
import json
import logging
import os
import queue
import signal
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from vendors.compat import override

from hydroc.cli import (PROFILE_PATHS,
                  diagnose, load_profile, save_profile)
from hydroc.core.hardware import Hardware
from hydroc.core import found, machine, version
from hydroc.gpu import device as gpu_device, mode as gpumode
from hydroc.gpu.readings import GpuReadings
from hydroc.performance import fanprofiles, power, presets
from hydroc.lighting import rgb
from hydroc.performance import modes as nativemode
from hydroc.security import apitoken
from hydroc.battery import dimming as batterylight, powersaver
from hydroc.battery import events as battery_events
from hydroc.core import events
from hydroc.core.gate import FirmwareGate
from hydroc.core.services import Services, Simple
from hydroc.apply import ApplyService, apply_saved
from hydroc.lpp import events as lpp_events
from hydroc.lpp.service import DockService
from hydroc.display import colorprofile, daemon as displayd
from hydroc.keyboard import lockkeys
from hydroc.performance.button import ProfileButton
from hydroc.support import logs, notify

log = logging.getLogger("hydroc.server")

# The LPP dock's link: one of this process's services, on its own thread and
# asyncio loop (hydroc.lpp.service). bleak is imported only when there's a
# dock to look for.
_dock = DockService()


def lpp_call(request: dict, timeout: float = 12.0) -> dict:
    """One request to the dock's link. With no link (no dock in config/, no
    bleak, turned off), "running": False and why: the UI hides the section."""
    return _dock.call(request, timeout)

# The page the daemon serves: ui/web/ in the checkout (or bundle) hydroc/ sits in.
UI_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "ui", "web")
HOST, PORT = "127.0.0.1", 8781

_ui_seen: dict = {}


def ui_build() -> str | None:
    """A fingerprint of the page this daemon serves, so an open window can
    tell the page it's running is no longer the one served, and reload. A
    window open across an update otherwise runs the old page against the
    new daemon for as long as it stays open. Rehashed only when the file
    changes."""
    path = os.path.join(UI_DIR, "index.html")
    try:
        st = os.stat(path)
        key = (st.st_mtime_ns, st.st_size)
        if _ui_seen.get("key") != key:
            with open(path, "rb") as fh:
                _ui_seen.update(key=key, build=hashlib.sha256(fh.read()).hexdigest()[:16])
        return _ui_seen["build"]
    except OSError:
        return None

_hw = Hardware()
_tokens = apitoken.TokenKeeper()


class Sampled:
    """One reading shared by every client, taken at most once per `max_age`.

    Each /api/telemetry used to read the EC itself, so EC traffic grew with the
    number of clients: the window, a shell widget, a script. Sustained EC
    traffic is the one load this project has seen stop the fans (the chassis
    notes in vendors/chassis/). Concurrent requests wait for the one read in flight rather than
    starting their own, and nobody asking means no reads at all.
    """

    def __init__(self, read, max_age: float = 0.9, clock=None) -> None:
        import time
        self._read = read
        self._max_age = max_age
        self._clock = clock or time.monotonic
        self._lock = threading.Lock()
        self._value = None
        self._at: float | None = None

    def get(self):
        with self._lock:
            now = self._clock()
            if self._at is None or now - self._at >= self._max_age:
                self._value = self._read()
                self._at = self._clock()
            return self._value


_telemetry = Sampled(lambda: _hw.telemetry())


def log_changes(what: str, changes) -> None:
    """One line per setting an apply touched: what it was, what it is now,
    and the error if it didn't take. Nothing to change is said too, so a
    silent log never means "did it even run?"."""
    if not changes:
        log.info("%s: nothing to change", what)
    for c in changes:
        if c.ok:
            log.info("%s: %s", what, c)
        else:
            log.warning("%s: %s", what, c)


_preset_seq = [0]          # presets put in force since start; see /api/telemetry


def cooling_now() -> str:
    """The cooling in force: the dock's while it's connected, else air."""
    return lpp_events.cooling.state or lpp_events.AIR.id


def coolings() -> list:
    """Every cooling this machine can be in, as records: air, and its dock's."""
    return lpp_events.kinds(lpp_events.dock())


def _preset_title(p, cooling: str) -> str:
    """A preset as a notification names it: with the cooling, if the
    machine has more than one."""
    kinds = coolings()
    if len(kinds) < 2:
        return p.name
    c = next((k for k in kinds if k.id == cooling), None)
    return f"{p.name} ({c.name})" if c else p.name


def presets_reply(m, profile: dict, state: dict) -> dict:
    """What every reply about presets carries."""
    c = cooling_now()
    return {"applied": presets.match(m, profile, state, c),
            "presets": presets.describe(m, profile, c, [k.id for k in coolings()]),
            "on_power": presets.on_power(profile)}


def apply_preset(pid: str, cooling: str | None = None) -> dict:
    """Put a preset in force and record it as intent: its mode, then its
    CPU and GPU power, each the preset's or handed back to the system.

    The fans are the user's own business, not the preset's: fan boost
    and fan curves taken from the system are written again after the
    mode, which may have reset them, as a mode change does.

    Its settings are those for the cooling in force (`cooling`, else the
    dock's while it's connected, else air).

    Shared by the HTTP route, the physical button and the events (the dock
    connected or not, mains or battery), so every path behaves identically
    -- none is a second, subtly different way to change the machine.
    """
    m = machine.get()
    profile, _ = load_profile()
    cooling = cooling or cooling_now()
    p = presets.find(m, profile, pid, cooling)
    if p is None:
        return {"ok": False, "error": f"unknown preset {pid!r}"}
    settings = {**power.carried(profile), **presets.settings_for(m, p)}
    for key, switch in presets.SETTINGS.items():
        if settings.get(switch):
            settings.pop(key, None)        # the system's: none of ours with it
    if profile.get("fan_boost") is not None:
        settings["fan_boost"] = profile["fan_boost"]
    # Against the profile it replaces, so a group the preset hands back to
    # the system is released.
    changes = _hw.apply(settings, previous=profile)
    log_changes(f"preset {p.label} ({cooling})", changes)
    _preset_seq[0] += 1
    bad = [c for c in changes if not c.ok]
    title = _preset_title(p, cooling)
    if bad:
        notify.notify(f"Preset {title}: not all of it took",
                      "; ".join(f"{c.setting}: {c.error}" for c in bad))
    else:
        notify.notify(f"Preset {title} applied")
    failed = {c.setting for c in changes if not c.ok}
    for k, v in _hw.normalize(settings).items():
        if k not in failed:
            profile[k] = v
    profile[presets.LAST_KEY] = p.id
    profile = presets.activate(profile, p)
    _save_quietly(profile)
    state = _hw.read_state()
    return {"ok": not failed, "preset": p.id, "cooling": cooling,
            **presets_reply(m, profile, state),
            "changes": [c.__dict__ for c in changes], "state": state}


def edit_presets(op: str, payload: dict) -> tuple[dict, int]:
    """The user's presets: save (the settings in force, or those given),
    rename, delete; activate, which makes any preset its mode's active
    one; and on-power, which names the preset a change to mains or battery
    puts in force. Only the profile changes; nothing is applied.

    Saving, which coolings the settings are for: `variants`, {cooling:
    settings}, each its own; else those given (or in force) for `cooling`
    if named; else, for the settings in force, the cooling in force when
    updating a preset and every cooling for a new one; else every cooling."""
    m = machine.get()
    profile, _ = load_profile()
    kinds = [k.id for k in coolings()]
    try:
        if op == "save":
            pid = payload.get("id")
            cooling = payload.get("cooling")
            if cooling is not None and cooling not in kinds:
                raise presets.PresetError(f"{cooling!r} isn't a cooling this machine has")
            variants = payload.get("variants")
            if variants is not None and (not isinstance(variants, dict)
                                         or not set(variants) <= set(kinds)):
                raise presets.PresetError(f"variants: expected some of {kinds}")
            if "base" in payload:
                base = payload.get("base")
                given = {k: payload.get(k) for k in presets.SETTINGS}
            else:
                now = presets.current(m, profile, _hw.read_state())
                base, given = now.base, {k: getattr(now, k) for k in presets.SETTINGS}
                if pid is not None and cooling is None:
                    cooling = cooling_now()
            profile, p = presets.save(m, profile, payload.get("name"), base,
                                      pid=pid, cooling=cooling, coolings=kinds,
                                      variants=variants, **given)
            if "base" not in payload:              # it is what's in force
                profile[presets.LAST_KEY] = p.id
                profile = presets.activate(profile, p)
            pid = p.id
        elif op == "activate":
            pid = payload.get("id")
            p = presets.find(m, profile, pid or "")
            if p is None:
                raise presets.PresetError(f"unknown preset {pid!r}")
            profile = presets.activate(profile, p)
        elif op == "rename":
            pid = payload.get("id")
            profile = presets.rename(m, profile, pid, payload.get("name"))
        elif op == "on-power":
            pid = payload.get("id")
            profile = presets.set_on_power(m, profile, payload.get("source"), pid)
        else:
            pid = payload.get("id")
            profile = presets.delete(profile, pid)
    except presets.PresetError as e:
        return {"ok": False, "error": str(e)}, 400
    try:
        save_profile(profile)
    except OSError as e:
        return {"ok": False, "error": str(e)}, 500
    log.info("preset %s: %s", op, pid)
    return {"ok": True, "id": pid, **presets_reply(m, profile, _hw.read_state())}, 200


def fan_reply(profile: dict) -> dict:
    """GET /api/fan, which every reply about fan profiles carries too: the
    curves, the profiles with their curves in each cooling, and which is
    in force by its curves in the cooling in force."""
    c, kinds = cooling_now(), coolings()
    out = power.fan_status(machine.get(), profile, _hw.read_state(),
                           busy=_hw.fan_state.phase, cooling=c,
                           coolings=[k.id for k in kinds])
    out["cooling"] = {"now": c, "kinds": [{"id": k.id, "name": k.name} for k in kinds]}
    spec, _ = power.fan_spec(machine.get())
    # The profile chosen for each cooling: put in force on going into it.
    out["chosen"] = {k.id: fanprofiles.chosen(spec, profile, k.id) for k in kinds} if spec else {}
    return out


def edit_fan_profiles(op: str, payload: dict) -> tuple[dict, int]:
    """The user's named fan curves: save, rename (to `to`), delete,
    choose. Only the profile changes.

    Saving: the curves for `cooling` (else the cooling in force); a new
    profile (`new`: refused if the name is taken) takes them in every
    cooling. Saved for the cooling in force, it's the one last put in
    force, so it's named over another alike. Choosing: `name` is the
    profile for `cooling`, put in force when the machine goes into it."""
    spec, why = power.fan_spec(machine.get())
    if spec is None:
        return {"ok": False, "error": why or "no fan curves here"}, 400
    profile, _ = load_profile()
    name = payload.get("name")
    kinds = [k.id for k in coolings()]
    try:
        if op == "save":
            cooling = payload.get("cooling") or cooling_now()
            if cooling not in kinds:
                raise fanprofiles.CurveError(f"{cooling!r} isn't a cooling this machine has")
            profile, name = fanprofiles.save(spec, profile, name, payload.get("curves"),
                                             cooling=cooling, coolings=kinds,
                                             new=bool(payload.get("new")))
            if cooling == cooling_now():
                profile[fanprofiles.LAST_KEY] = name
        elif op == "choose":
            cooling = payload.get("cooling")
            if cooling not in kinds:
                raise fanprofiles.CurveError(f"{cooling!r} isn't a cooling this machine has")
            profile = fanprofiles.choose(spec, profile, name, cooling)
        elif op == "rename":
            profile, name = fanprofiles.rename(spec, profile, name, payload.get("to"))
        else:
            profile = fanprofiles.delete(profile, name)
    except fanprofiles.CurveError as e:
        return {"ok": False, "error": str(e)}, 400
    try:
        save_profile(profile)
    except OSError as e:
        return {"ok": False, "error": str(e)}, 500
    log.info("fan profile %s: %s", op, name)
    return {"ok": True, "name": name, **fan_reply(profile)}, 200


def apply_fan_profile(name: str, cooling: str | None = None) -> tuple[dict, int]:
    """Put a fan profile's curves in force, those for `cooling` (else the
    cooling in force), taking the fans from the system if they were its,
    and record it as intent and as the one last put in force.

    Shared by the HTTP route and the cooling changing, so both behave
    identically."""
    spec, why = power.fan_spec(machine.get())
    if spec is None:
        return {"ok": False, "error": why or "no fan curves here"}, 400
    profile, _ = load_profile()
    cooling = cooling or cooling_now()
    curves = fanprofiles.curves_of(spec, profile, name, cooling)
    if curves is None:
        return {"ok": False, "error": f"unknown fan profile {name!r}"}, 400
    settings = {"fan_curve_system": False,
                **{f"fan_curve_{f}": pts for f, pts in curves.items()}}
    changes = _hw.apply(settings, previous=profile)
    log_changes(f"fan profile {name} ({cooling})", changes)
    bad = [c for c in changes if not c.ok]
    if bad:
        notify.notify(f"Fan profile {name}: not all of it took",
                      "; ".join(f"{c.setting}: {c.error}" for c in bad))
    failed = {c.setting for c in bad}
    for k, v in _hw.normalize(settings).items():
        if k not in failed:
            profile[k] = v
    profile[fanprofiles.LAST_KEY] = name
    profile = fanprofiles.choose(spec, profile, name, cooling)
    _save_quietly(profile)
    return {"ok": not failed, "name": name, "applied_cooling": cooling,
            "changes": [c.__dict__ for c in changes], **fan_reply(profile)}, 200


def follow_fans(was: str | None, now: str) -> None:
    """The dock connected or not: put in force the curves for the new
    cooling of the fan profile running (fanprofiles.to_follow). Curves of
    no profile, or the fans the system's, are left as they are."""
    spec, _ = power.fan_spec(machine.get())
    if spec is None:
        return
    profile, _ = load_profile()
    name = fanprofiles.to_follow(spec, profile, power.fan_intent(spec, profile),
                                 was=was, now=now, coolings=[k.id for k in coolings()])
    if name is None:
        log.info("cooling %s: the fans stay as they are", now)
        return
    log.info("cooling %s -> %s: fan profile %s", was, now, name)
    apply_fan_profile(name, cooling=now)


def _save_quietly(profile: dict) -> None:
    """Save the profile; a failure is logged, not raised: the hardware has
    already changed, and the reply should say what it did."""
    try:
        save_profile(profile)
    except OSError as e:
        log.warning("the profile was not saved: %s", e)


def apply_native(name: str, boost: bool | None = None) -> dict:
    """Hand the machine to the EC in one of its own modes.

    `boost` rides along so that selecting a mode and setting boost is one
    reconcile rather than two, on a machine with fan boost; on one without
    apply() drops it. Left None, the saved setting is put back after the
    mode, which may have cleared it. So are the power limits and fan curves
    the user has taken from the system: the firmware resets what the mode
    sets.
    """
    profile, _ = load_profile()
    settings = {"native_mode": name, **power.carried(profile)}
    if boost is not None:
        settings["fan_boost"] = bool(boost)
    elif profile.get("fan_boost") is not None:
        settings["fan_boost"] = profile["fan_boost"]
    changes = _hw.apply(settings)
    log_changes(f"mode {name}", changes)
    failed = {c.setting for c in changes if not c.ok}
    if "native_mode" not in failed:
        profile["native_mode"] = name
    if boost is not None and "fan_boost" not in failed:
        profile["fan_boost"] = bool(boost)
    _save_quietly(profile)
    state = _hw.read_state()
    return {"ok": not failed, "native_mode": name,
            "active": state.get("native_mode"),
            "boost": state.get("fan_boost"),
            "changes": [c.__dict__ for c in changes], "state": state}


def _on_profile_button() -> None:
    """Physical button: put the next preset in force, the machine's own
    and then the user's, round again.

    Resolved from live hardware rather than a remembered name, so a press
    after the firmware changed the mode on its own moves from where the
    machine actually is. It walks the modes, putting each one's active
    preset in force; from Custom, it moves on from the mode in force. A
    machine without modes does nothing.
    """
    state = _hw.read_state()
    profile, _ = load_profile()
    m = machine.get()
    mode = presets.current(m, profile, state).base
    nxt = presets.next_in_cycle(m, profile, mode)
    if nxt is None:
        log.info("profile button: this machine has no modes to cycle")
        return
    log.info("profile button: %s -> %s", mode, nxt)
    apply_preset(nxt)


def follow_cooling(was: str | None, now: str) -> None:
    """The dock connected or not: the fans first (follow_fans), then the
    settings for the new cooling of the preset that was running, else of
    the one active in the mode in force (presets.to_follow). A preset's
    settings in one cooling share its mode, so the curves just written
    aren't reset. `was` None is the state at start: only what was left
    running by another cooling's settings is moved."""
    m = machine.get()
    if m is None:
        return
    follow_fans(was, now)
    profile, _ = load_profile()
    state = _hw.read_state()
    pid = presets.to_follow(m, profile, state, was, now, [k.id for k in coolings()])
    if pid is None:
        log.info("cooling %s: nothing to change", now)
        return
    log.info("cooling %s -> %s: preset %s", was, now, pid)
    apply_preset(pid, cooling=now)


def _on_cooling(t) -> None:
    if t.now is not None:
        follow_cooling(t.was, t.now)


def follow_power(was: str | None, now: str | None) -> None:
    """Mains or battery changed: put in force the preset named for the new
    source, in the cooling in force. None named, nothing changes: the
    preset running stays. At start (`was` None) nothing is applied, as the
    machine didn't change source."""
    if was is None or now is None:
        return
    m = machine.get()
    if m is None:
        return
    profile, _ = load_profile()
    pid = presets.for_power(m, profile, now)
    if pid is None:
        log.info("power %s: no preset named for it", now)
        return
    log.info("power %s -> %s: preset %s", was, now, pid)
    apply_preset(pid)


def _on_power_source(t) -> None:
    follow_power(t.was, t.now)


_button = ProfileButton(_on_profile_button)
_sessions = lockkeys.SessionWatcher(lambda: load_profile()[0])


def _kbd_set(n: int) -> None:
    r = rgb.set_brightness(n)
    if not r.get("ok"):
        raise OSError(r.get("error") or "keyboard brightness write failed")


_battery_light = batterylight.BatteryLighting(
    rgb.keyboard_brightness, _kbd_set, rgb.apply_chinbar_profile)


_power_saver = powersaver.PowerSaver()
_DGPU = gpu_device.find_dgpu()
# The GPU's figures, apart from the rest: only read while a page asks for
# them (?gpu=1), so an open window with no GPU graph never queries it.
_gpu_reader = GpuReadings(_DGPU)
_gpu_telemetry = Sampled(lambda: dataclasses.asdict(_gpu_reader.read()))


def _on_battery(ext: bool | None) -> bool | None:
    return None if ext is None else not ext


class PowerWatcher:
    """Power Saver and battery lighting, on unplug and plug-in.

    A subscriber, not a loop: hydroc.battery.events says when the machine
    goes on mains or battery, the events hub when it wakes from sleep and
    when a device comes back after, and the API when either setting
    changes. Each acts only when (power, its setting) has changed.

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

    def __init__(self) -> None:
        self.last: dict = {}
        self.saver_last: dict = {}
        self.error: str | None = None
        self._seen = None
        self._seen_saver = None
        self._kbd_resume_until: float | None = None
        self._timer: threading.Timer | None = None
        self._lock = threading.RLock()
        self._hub: events.Hub | None = None

    def start(self, hub: events.Hub) -> None:
        """Subscribe, and reconcile once for the state at start."""
        self._hub = hub
        battery_events.power_source.subscribe(lambda _t: self.reconcile())
        hub.on_resume(self.on_resume)
        hub.on_uevent(("usb", "hidraw"), self._on_device)
        hub.on_start(self.reconcile)

    # -- the triggers ------------------------------------------------------

    def on_resume(self) -> None:
        import time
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
        t = threading.Timer(seconds, (lambda: hub.call(fn)) if hub else fn)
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
        import time
        with self._lock:
            until = self._kbd_resume_until
            if until is None:
                return
            profile, _ = load_profile()
            ext = batterylight.on_external_power()
            try:
                r = _battery_light.resume(
                    powersaver.lighting_profile(profile, _on_battery(ext)))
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
        lp = powersaver.lighting_profile(profile, _on_battery(ext))
        return (ext, batterylight.mode_of(lp))

    def _saver(self, profile: dict, ext: bool | None) -> None:
        key = (ext, powersaver.mode_of(profile))
        if key == self._seen_saver:
            return
        self._seen_saver = key
        r = _power_saver.reconcile(profile, _on_battery(ext))
        if r.get("changed") or not self.saver_last:
            self.saver_last = r
        if r.get("changed"):
            log.info("power saver: %s", "; ".join(r.get("actions") or ["no change"]))
            for e in r.get("errors") or []:
                log.warning("power saver: %s", e)

    def reconcile(self, force: bool = False) -> None:
        """Bring both in line with the power source and the profile now.
        `force`: even if neither has changed."""
        with self._lock:
            try:
                if force:
                    self._seen = self._seen_saver = None
                profile, _ = load_profile()
                ext = batterylight.on_external_power()
                self._saver(profile, ext)
                key = self.light_key(profile, ext)
                if key != self._seen:
                    self._seen = key
                    self.last = _battery_light.reconcile(
                        powersaver.lighting_profile(profile, _on_battery(ext)),
                        _on_battery(ext))
                    if self.last.get("changed"):
                        log.info("battery lighting: %s",
                                 "; ".join(self.last["actions"]))
                if self.error is not None:
                    log.info("power watcher: recovered")
                self.error = None
            except (Exception, SystemExit) as e:            # noqa: BLE001
                # SystemExit: an unreadable profile (load_profile).
                if str(e) != self.error:
                    log.exception("power watcher: %s (trying again in %d s)",
                                  e, self.REASSERT_S)
                self.error = str(e)
                self._seen = self._seen_saver = None
            self._arm()


class RtxWatch:
    """How long the RTX has been awake, as far as anyone has looked: read
    when asked, since runtime PM announces nothing."""

    def __init__(self) -> None:
        self.awake_since: float | None = None

    def read(self) -> str | None:
        import time
        state = gpu_device.rtx_state(_DGPU)
        if state == "active":
            self.awake_since = self.awake_since or time.time()
        else:
            self.awake_since = None
        return state


_rtx = RtxWatch()
_power = PowerWatcher()


def _remember_kb_brightness(result: dict, value) -> None:
    """Record the keyboard level the user applied, for battery lighting to
    restore -- the keyboard's own readback cannot be trusted (batterylight)."""
    try:
        v = int(value)
    except (TypeError, ValueError):
        return
    if not result.get("ok") or not 0 <= v <= batterylight.KEYBOARD_MAX:
        return
    profile, _ = load_profile()
    if profile.get("kb_brightness") != v:
        profile["kb_brightness"] = v
        try:
            save_profile(profile)
        except OSError:
            pass


def _watcher_status() -> dict:
    """Whether anything is listening for unplug and plug-in, and how the
    last try went."""
    return {"running": events.hub.running,
            "error": _power.error or events.hub.error,
            "events": events.hub.status()}


def battery_lighting_status() -> dict:
    profile, _ = load_profile()
    ext = batterylight.on_external_power()
    return {"mode": batterylight.mode_of(profile), "modes": list(batterylight.MODES),
            "on_battery": None if ext is None else not ext,
            "watcher": _watcher_status(),
            **_battery_light.status()}


def power_saver_status() -> dict:
    import time
    profile, _ = load_profile()
    ext = batterylight.on_external_power()
    on_battery = _on_battery(ext)
    rtx_state = _rtx.read()
    rtx = {"present": _DGPU is not None, "state": rtx_state,
           "awake_s": (round(time.time() - _rtx.awake_since)
                       if _rtx.awake_since else None)}
    if rtx_state == "active":
        # A /proc walk, so only when there is something to explain.
        rtx["holders"] = gpu_device.dgpu_holders(_DGPU)
    hz = powersaver.panel_refresh()
    return {"mode": powersaver.mode_of(profile), "modes": list(powersaver.MODES),
            "on_battery": on_battery,
            "wanted": powersaver.wanted(profile, on_battery),
            **_power_saver.status(),
            "last": _power.saver_last,
            "rtx": rtx,
            "panel_hz": hz, "panel_hz_target": powersaver.PANEL_HZ,
            "brightness_cap_pct": powersaver.BRIGHTNESS_CAP_PCT,
            "watcher": _watcher_status()}


def locks_status() -> dict:
    st = lockkeys.state()
    profile, _ = load_profile()
    st["defaults"] = {lock: profile.get(spec.profile_key)
                      for lock, spec in lockkeys.LOCKS.items()}
    st["session_watcher"] = {"running": _sessions.is_alive(),
                             "error": _sessions.error}
    return st


def set_lock(payload: dict) -> tuple[dict, int]:
    """POST /api/locks: {lock, on: true|false|null}.

    true/false sets the lock now and saves it as the default; null clears the
    default and touches nothing. A set that did not take is not saved -- a
    default the keyboard will not hold would fail at every session start.
    """
    lock = payload.get("lock")
    on = payload.get("on")
    if lock not in lockkeys.LOCKS or on not in (True, False, None):
        return {"ok": False, "error": "want {lock: num|caps, on: true|false|null}"}, 400
    result = {"ok": True, "lock": lock}
    if on is not None:
        result = lockkeys.set_lock(lock, on)
        if not result["ok"]:
            return {**result, "locks": locks_status()}, 200
    profile, _ = load_profile()
    profile[lockkeys.LOCKS[lock].profile_key] = on
    try:
        result["persisted"] = save_profile(profile)
    except OSError as e:
        result["persisted"] = f"failed: {e}"
    return {**result, "locks": locks_status()}, 200


def icc_fetch() -> dict:
    """POST /api/icc/fetch: the Windows app's "Restore", done by the daemon
    because the system serial is readable only by root."""
    source = machine.peripherals().panel
    if source is None:
        return {"ok": False, "error": "this machine has no factory colour profile "
                                      "server in config/"}
    panel = colorprofile.internal_panel()
    if not panel:
        return {"ok": False, "error": "built-in panel not found"}
    try:
        _, data, _ = colorprofile.fetch(panel["panel_id"],
                                        colorprofile.system_serial(),
                                        colorprofile.ethernet_mac(), source.url)
        colorprofile.store(panel["panel_id"], data, source.source)
    except (colorprofile.ColorProfileError, OSError) as e:
        return {"ok": False, "error": str(e), "icc": colorprofile.status()}
    return {"ok": True, "icc": colorprofile.status()}


class Handler(BaseHTTPRequestHandler):
    server_version = "hydrocd/0.1"

    # (code, payload) of the reply sent, for the line do_POST logs.
    _replied: tuple[int, object] | None = None

    @override
    def log_message(self, fmt, *args):
        # Every request, the UI's 1 Hz polling included: --verbose only.
        log.debug("%s %s", self.address_string(), fmt % args)

    @override
    def log_error(self, fmt, *args):
        # send_error() and a malformed or timed-out request.
        log.warning("%s: %s", self._line(), fmt % args)

    # -- the two methods: dispatch, then say what happened ----------------

    def _line(self) -> str:
        return getattr(self, "requestline", "") or "request"

    def do_GET(self):
        self._guarded(self._get)

    def do_POST(self):
        route = self.path.split("?")[0]
        if not self._guarded(self._post):
            return
        if self._replied is None:                  # send_error() logged it
            return
        code, body = self._replied
        if code == 403:                            # _post said why, in full
            return
        ok = not (isinstance(body, dict) and body.get("ok") is False)
        if code < 400 and ok:
            log.info("POST %s -> %d", route, code)
        else:
            err = body.get("error") if isinstance(body, dict) else None
            log.warning("POST %s -> %d: %s", route, code,
                        err or "failed (no error given)")

    def _guarded(self, method) -> bool:
        """Run a handler; False if it raised. A client that hung up is a
        line at debug level. Anything else is a bug: its traceback goes to
        the log and the client gets a 500 naming it, rather than a
        connection that closes with no reply."""
        self._replied = None                       # keep-alive reuses self
        try:
            method()
            return True
        except (BrokenPipeError, ConnectionResetError):
            log.debug("%s: the client hung up before the reply",
                      self._line())
        # SystemExit too: load_profile() raises it for a profile it can't
        # read, and in a request thread it would end the thread silently.
        except (Exception, SystemExit) as e:                    # noqa: BLE001
            log.exception("%s failed", self._line())
            if self._replied is None:
                try:
                    self._json({"ok": False, "error":
                                f"the daemon failed: {type(e).__name__}: {e} "
                                "(journalctl -u hydroc-server)"}, 500)
                except OSError:
                    pass
        return False

    # -- helpers ----------------------------------------------------------

    def _json(self, payload, code=200):
        body = json.dumps(payload).encode()
        self._replied = (code, payload)            # nothing sent before this
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _log_stream(self) -> None:
        """The server's log, as Server-Sent Events: the lines kept after
        `?after=<run>-<seq>` (or the Last-Event-ID a reconnecting
        EventSource sends), then each new one as it's logged, until the
        client goes. A comment line every LOG_KEEPALIVE_S keeps an idle
        stream open and notices a client that left.

        Gated like a POST: the log names devices, paths and errors, and a
        page the owner visits could otherwise read it through a name that
        resolves to 127.0.0.1 (the Host check), as could another account
        sharing loopback (the token). The token comes in its header, so
        the app reads this with fetch() rather than EventSource, which
        could only put it in the URL, and so in the request log."""
        from urllib.parse import parse_qs, urlsplit
        bad = self._cross_site()
        if not bad and not _tokens.check(self.headers.get(apitoken.HEADER)):
            bad = f"no valid {apitoken.HEADER}"
        if bad:
            log.warning("GET /api/logs/stream refused: %s", bad)
            return self._json({"ok": False, "token": False,
                               "error": f"refused: {bad}"}, 403)
        asked = self.headers.get("Last-Event-ID") or \
            parse_qs(urlsplit(self.path).query).get("after", [""])[0]
        kept, q = logs.recent.subscribe(resume_after(asked))
        try:
            self._replied = (200, None)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.close_connection = True
            for line in kept:
                self.wfile.write(sse(line))
            while True:
                try:
                    self.wfile.write(sse(q.get(timeout=LOG_KEEPALIVE_S)))
                except queue.Empty:
                    self.wfile.write(b": keepalive\n\n")
        finally:
            logs.recent.unsubscribe(q)

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n))
        except ValueError:
            return {}

    def _file(self, rel: str):
        path = os.path.normpath(os.path.join(UI_DIR, rel.lstrip("/")))
        # commonpath, not startswith. UI_DIR ends in "web", so a startswith
        # check also accepts a sibling named web_anything -- ../web_secret/x
        # normalises to a path that passes. No such directory exists today,
        # which makes this one mkdir away rather than safe.
        try:
            contained = os.path.commonpath([UI_DIR, path]) == UI_DIR
        except ValueError:                      # different drives, or relative
            contained = False
        if not contained or not os.path.isfile(path):
            self.send_error(404)
            return
        ctype = ("text/html" if path.endswith(".html") else
                 "text/css" if path.endswith(".css") else
                 "application/javascript" if path.endswith(".js") else
                 "application/octet-stream")
        with open(path, "rb") as fh:
            data = fh.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    # -- routes -----------------------------------------------------------

    def _get(self):
        route = self.path.split("?")[0]
        if route == "/api/status":
            return self._json(_hw.status())
        if route == "/api/logs/stream":
            return self._log_stream()
        if route == "/api/telemetry":
            # With the count of presets put in force, the fan curves'
            # changes and the cooling, so an open window sees a button
            # press, the curves read or written, or the dock connecting
            # within a second rather than at its next full refresh.
            gpu = _gpu_telemetry.get() if "gpu=1" in self.path.partition("?")[2] else {}
            return self._json({**(_telemetry.get() or {}), **gpu,
                               "preset_seq": _preset_seq[0],
                               "fan_seq": _hw.fan_state.seq,
                               "cooling": cooling_now(),
                               "held": _gate.held})
        if route == "/api/gate":
            return self._json(_gate.status())
        if route == "/api/rgb/status":
            kb_ok, kb_why = rgb.keyboard_available()
            cb_ok, cb_why = rgb.chinbar_available()
            return self._json({"keyboard": kb_ok, "keyboard_error": kb_why,
                               "chinbar": cb_ok, "chinbar_error": cb_why})
        if route == "/api/health":
            checks = diagnose(_hw)
            failed = [c for c in checks if not c["ok"] and not c["optional"]
                      and not c.get("unknown")]
            return self._json({
                "checks": checks,
                "ok": not failed,
                "failed": len(failed),
                "repairable": any(c.get("repair") for c in failed),
            })
        if route == "/api/presets":
            state = _hw.read_state()
            profile, _ = load_profile()
            m = machine.get()
            now = presets.current(m, profile, state)
            return self._json({
                **presets_reply(m, profile, state),
                # Each preset has settings for each of these; `now`'s are
                # the ones in force.
                "cooling": {"now": cooling_now(),
                            "kinds": [{"id": k.id, "label": k.label, "icon": k.icon,
                                       "name": k.name} for k in coolings()]},
                # What's in force, as a preset: the base a "Save as preset"
                # starts from, and what Custom shows.
                "current": {"base": now.base,
                            **{k: getattr(now, k) for k in presets.SETTINGS}},
                # The machine's own modes, listed beside ours because they
                # are a different kind of thing: these hand control to the
                # EC, the presets above keep it here.
                "native": nativemode.describe(machine.get()),
                "native_active": state.get("native_mode"),
                "button": _button.status()})
        if route == "/api/found":
            # What the hardware was holding before the boot apply wrote to it.
            # None until the first boot after this shipped.
            return self._json(found.read() or {"none": True})

        if route == "/api/gpu":
            return self._json(gpumode.status())
        if route == "/api/locks":
            return self._json(locks_status())
        if route == "/api/icc":
            return self._json(colorprofile.status())
        if route == "/api/battery-lighting":
            return self._json(battery_lighting_status())
        if route == "/api/power-saver":
            return self._json(power_saver_status())
        if route == "/api/display":
            # A user-session service (Wayland), reached by its socket. Root
            # never resolves the user's $HOME.
            return self._json(displayd.call({"op": "status"}))

        if route == "/api/fan":
            # The curves' shape and limits are the machine's class's.
            return self._json(fan_reply(load_profile()[0]))
        if route == "/api/power":
            return self._json(power.status(machine.get(), load_profile()[0]))

        if route == "/api/rgb/effects":
            return self._json(rgb.effect_params())
        if route == "/api/lpp":
            return self._json(lpp_call({"op": "status"}))
        if route == "/api/services":
            return self._json(_services.status())
        if route == "/api/state":
            profile, src = load_profile()
            # One reading, used twice. Two calls here meant two passes over
            # the EC per poll, and a drift report computed against a snapshot
            # the caller never saw.
            state = _hw.read_state()
            return self._json({
                "state": state,
                "profile": profile,
                "profile_source": src,
                "drift": _hw.drift(profile, state),
                "status": _hw.status(),
                "ui": ui_build(),
            })
        if route in ("/", "/index.html"):
            return self._file("index.html")
        return self._file(route)

    def _allowed(self) -> tuple[frozenset, frozenset]:
        """Acceptable Host and Origin values, for the port actually bound.

        Not the module's PORT constant: the daemon can be started on another
        port and the tests bind an ephemeral one. Deriving the check from a
        constant the server is not listening on rejects every legitimate
        request while still accepting nothing useful.
        """
        try:
            port = self.server.server_address[1]
        except Exception:
            port = PORT
        hosts = frozenset({f"127.0.0.1:{port}", f"localhost:{port}",
                           f"[::1]:{port}"})
        return hosts, frozenset(f"http://{h}" for h in hosts)

    def _cross_site(self) -> str | None:
        """Why this POST should be refused, or None.

        This daemon runs as root and POST routes write non-volatile EFI
        variables (/api/gpu/set) and shell out to the installer
        (/api/repair). Binding to loopback does not protect any of that: a
        page the owner visits can POST to 127.0.0.1 from their browser, and
        /api/gpu/set's two-gate design is no obstacle to a page that simply
        sets both gates.

        A browser always sends Origin on a cross-origin POST and cannot
        suppress it, so rejecting a foreign Origin stops this. A *missing*
        Origin is allowed here, because curl and the project's own scripts do
        not send one. That used to be the whole check, on the argument that
        anyone able to run curl here did not need the daemon -- true of the
        owner, not of other accounts or sandboxed apps sharing loopback. The
        token check in do_POST covers those (hydroc/security/apitoken.py).

        Host is checked too, which is what stops DNS rebinding: a name that
        resolves to 127.0.0.1 arrives with its own Host.
        """
        hosts, origins = self._allowed()
        origin = self.headers.get("Origin")
        if origin and origin not in origins:
            return f"cross-origin POST from {origin}"
        host = (self.headers.get("Host") or "").lower()
        if host and host not in hosts:
            return f"unexpected Host {host!r}"
        return None

    def _post(self):
        route = self.path.split("?")[0]
        bad = self._cross_site()
        if bad:
            log.warning("POST %s refused: %s", route, bad)
            return self._json({"ok": False, "error": f"refused: {bad}"}, 403)
        presented = self.headers.get(apitoken.HEADER)
        if not _tokens.check(presented):
            log.warning(
                "POST %s refused: %s", route,
                f"no {apitoken.HEADER} header (a client other than the app?)"
                if not presented else
                f"a stale {apitoken.HEADER}: the window holds a token this "
                f"daemon didn't issue (now in {_tokens.path}); reopen the "
                "app window")
            return self._json({"ok": False, "token": False,
                               "error": "refused: this needs the HydroControl app "
                                        f"(no valid {apitoken.HEADER})"}, 403)
        payload = self._body()
        log.debug("POST %s %.500s", route, json.dumps(payload))

        if route == "/api/gate":
            return self._json(_gate.answer(str(payload.get("choice", ""))))
        if _gate.held:
            # Nothing is written until the owner has answered for this
            # machine and its firmware (hydroc.core.gate).
            return self._json({"ok": False, "held": True, "error":
                               "held: HydroControl hasn't been cleared to run "
                               "on this machine's firmware; answer the app's "
                               "question first"}, 423)

        if route == "/api/gpu/set":
            # Not folded into /api/apply on purpose. Everything that route
            # touches is volatile EC state a power cycle undoes; this writes
            # non-volatile firmware. It gets its own endpoint and its own
            # explicit confirm so it cannot be reached by a stray settings dict.
            # Note: `payload` is already read above. Reading the body a second
            # time here blocks forever -- the client has sent exactly
            # Content-Length bytes and is waiting on us, so rfile.read() never
            # returns and the request hangs with no reply and no write.
            try:
                return self._json(gpumode.set_mode(
                    payload.get("mode", ""),
                    confirm=bool(payload.get("confirm")),
                    acknowledge_risks=bool(payload.get("acknowledge_risks"))))
            except gpumode.GpuModeError as e:
                return self._json({"ok": False, "error": str(e)}, 400)
            except OSError as e:
                return self._json({"ok": False, "error": f"firmware write failed: {e}"}, 500)

        if route == "/api/locks":
            body, code = set_lock(payload)
            return self._json(body, code)

        if route == "/api/icc/fetch":
            return self._json(icc_fetch())

        if route == "/api/battery-lighting":
            mode = payload.get("mode")
            if mode not in batterylight.MODES:
                return self._json({"ok": False,
                                   "error": f"mode must be one of {batterylight.MODES}"}, 400)
            profile, _ = load_profile()
            profile[batterylight.KEY] = mode
            try:
                save_profile(profile)
            except OSError as e:
                return self._json({"ok": False, "error": str(e)}, 500)
            ext = batterylight.on_external_power()
            try:
                # Through Power Saver: while it is engaged the lights stay off
                # whatever this setting says, and it takes effect on release.
                res = _battery_light.reconcile(
                    powersaver.lighting_profile(profile, _on_battery(ext)),
                    _on_battery(ext))
            except Exception as e:                          # noqa: BLE001
                return self._json({"ok": False, "error": str(e),
                                   **battery_lighting_status()})
            _power._seen = _power.light_key(profile, ext)   # already handled
            return self._json({"ok": True, "result": res, **battery_lighting_status()})

        if route == "/api/power-saver":
            mode = payload.get("mode")
            if mode not in powersaver.MODES:
                return self._json({"ok": False,
                                   "error": f"mode must be one of {powersaver.MODES}"}, 400)
            profile, _ = load_profile()
            profile[powersaver.KEY] = mode
            try:
                save_profile(profile)
            except OSError as e:
                return self._json({"ok": False, "error": str(e)}, 500)
            # Through the watcher, lighting included: one code path for
            # every transition, not a second one here.
            _power.reconcile(force=True)
            return self._json({"ok": True, **power_saver_status()})

        if route == "/api/display":
            req = {"op": "set"}
            for k in ("mode", "params", "reset"):
                if k in payload:
                    req[k] = payload[k]
            return self._json(displayd.call(req))

        if route == "/api/apply":
            desired = payload.get("settings")
            saved, _ = load_profile()
            if desired is None:                    # apply the saved profile
                desired = saved
            # A change of intent is applied against the profile it replaces,
            # so a group switched back to the system's is released, once.
            changes = _hw.apply(desired, dry_run=bool(payload.get("dry_run")),
                                previous=saved if payload.get("persist") else None)
            if not payload.get("dry_run"):
                log_changes("apply" if payload.get("persist") else "re-apply",
                            changes)

            # A user changing a control is a change of INTENT, so it must be
            # recorded in the profile too -- otherwise drift() compares the new
            # hardware value against the stale profile, reports it as drift,
            # and "Re-apply" helpfully undoes what the user just asked for.
            # Only "Re-apply" itself (persist=false) writes hardware without
            # touching intent, because it is restoring the profile, not changing it.
            persisted = None
            if payload.get("persist") and not payload.get("dry_run"):
                failed = {c.setting for c in changes if not c.ok}
                profile, _ = load_profile()
                # Persist what the hardware can hold, not what was asked for --
                # an unrepresentable value (odd PL4) would read back different
                # forever and show as drift nothing can clear.
                for k, v in _hw.normalize(desired or {}).items():
                    if k not in failed:
                        profile[k] = v
                try:
                    persisted = save_profile(profile)
                except OSError as e:
                    persisted = f"failed: {e}"

            return self._json({
                "changes": [c.__dict__ for c in changes],
                "ok": all(c.ok for c in changes),
                "state": _hw.read_state(),
                "persisted": persisted,
            })

        if route == "/api/repair":
            # The same code as `make repair` (install/repair.py): rebuild the
            # module, load acpi_call, or reload a driver whose EC stopped
            # listening -- whichever the failed checks call for. Gated on a
            # check actually having failed, so the button cannot reinstall a
            # healthy system by accident. The daemon is already root.
            import subprocess
            from install import repair
            if not repair.plan(diagnose(_hw)):
                return self._json({"ok": False,
                                   "error": "nothing to repair"}, 409)
            root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            try:
                r = repair.run_as_subprocess(root)
                out = "\n".join((r.stdout + r.stderr).splitlines()[-30:])
                return self._json({"ok": r.returncode == 0, "output": out,
                                   "checks": diagnose(_hw)})
            except subprocess.TimeoutExpired:
                return self._json({"ok": False,
                                   "error": "the repair took too long"}, 504)
            except OSError as e:
                return self._json({"ok": False, "error": str(e)}, 500)

        if route == "/api/preset":
            return self._json(apply_preset(payload.get("preset", "")))

        if route in ("/api/presets/save", "/api/presets/rename",
                     "/api/presets/delete", "/api/presets/activate",
                     "/api/presets/on-power"):
            return self._json(*edit_presets(route.rsplit("/", 1)[1], payload))

        if route in ("/api/fan/profiles/save", "/api/fan/profiles/rename",
                     "/api/fan/profiles/delete", "/api/fan/profiles/choose"):
            return self._json(*edit_fan_profiles(route.rsplit("/", 1)[1], payload))
        if route == "/api/fan/profiles/apply":
            return self._json(*apply_fan_profile(str(payload.get("name") or "")))

        if route == "/api/native":
            name = payload.get("mode", "")
            if name not in nativemode.ids(machine.get()):
                return self._json(
                    {"ok": False, "error": f"unknown mode {name!r}"}, 400)
            boost = payload.get("boost")
            return self._json(apply_native(
                name, None if boost is None else bool(boost)))

        if route == "/api/rgb/perkey":
            res = rgb.apply_per_key(
                payload.get("colors") or {},
                brightness=payload.get("brightness"),
                save=bool(payload.get("save")),
                correct=bool(payload.get("correct", False)))
            _remember_kb_brightness(res, payload.get("brightness"))
            return self._json(res)

        if route == "/api/rgb/effect":
            res = rgb.apply_effect(
                payload.get("name", "rainbow"),
                speed=int(payload.get("speed", 5)),
                brightness=int(payload.get("brightness", 25)),
                color_idx=int(payload.get("color_idx", 8)),
                direction_idx=int(payload.get("direction_idx", 1)),
                save=bool(payload.get("save")),
                reactive=bool(payload.get("reactive")))
            _remember_kb_brightness(res, payload.get("brightness", 25))
            return self._json(res)

        if route == "/api/rgb/off":
            # Recorded as level 0, so battery lighting and waking leave it dark.
            res = rgb.turn_off()
            _remember_kb_brightness(res, 0)
            return self._json(res)

        if route == "/api/rgb/chinbar":
            mode = payload.get("mode", "static")
            colour = payload.get("color", "#8CBF73")
            bri = int(payload.get("brightness", 100))
            speed = int(payload.get("speed", 5))
            result = rgb.chinbar(mode, hexcol=colour, brightness=bri, speed=speed)

            # Changing a control is a change of intent, so record it -- same rule
            # as /api/apply. The bar is volatile and reports nothing back, so the
            # profile is the only place this setting can survive a power cycle.
            if result.get("ok"):
                profile, _ = load_profile()
                profile.update({"chin_mode": mode, "chin_color": colour,
                                "chin_brightness": bri, "chin_speed": speed})
                try:
                    result["persisted"] = save_profile(profile)
                except OSError as e:
                    result["persisted"] = f"failed: {e}"
            return self._json(result)

        if route == "/api/lpp/curves":
            # Each of "fan" and "pump" given: its curve, or null for the
            # system's. The dock service checks them.
            req = {"op": "curves", **{k: payload[k] for k in ("fan", "pump") if k in payload}}
            return self._json(lpp_call(req))

        if route == "/api/lpp/light":
            # "effect": "system", "off" or one of the dock's, and "color"
            # for one. Kept whether the dock is connected or not.
            req = {"op": "light", **{k: payload[k] for k in ("effect", "color") if k in payload}}
            return self._json(lpp_call(req))

        if route == "/api/lpp/prime":
            # The dock's fill routine (about a minute), or {"cancel": true}
            # to stop it. It runs on the link's loop; this returns at once.
            op = "prime_cancel" if payload.get("cancel") else "prime"
            return self._json(lpp_call({"op": op}))

        if route == "/api/lpp/disconnect":
            # The dock's BLE link drops, so cooling turns to air on its own.
            return self._json(lpp_call({"op": "disconnect"}))

        if route == "/api/lpp/reconnect":
            # A rescan plus connect can take the full scan timeout twice over.
            return self._json(lpp_call({"op": "reconnect"}, timeout=40.0))

        if route == "/api/profile":
            dest = PROFILE_PATHS[0]
            try:
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with open(dest, "w") as fh:
                    json.dump(payload.get("profile", {}), fh, indent=2)
                    fh.write("\n")
            except OSError as e:
                return self._json({"ok": False, "error": str(e)}, 500)
            return self._json({"ok": True, "path": dest})

        self.send_error(404)


LOG_KEEPALIVE_S = 15.0


def sse(line) -> bytes:
    """One log line as a Server-Sent Event, "<run>-<seq>" its id."""
    data = json.dumps({**dataclasses.asdict(line), "run": logs.RUN})
    return f"id: {logs.RUN}-{line.seq}\ndata: {data}\n\n".encode()


def resume_after(asked: str) -> int:
    """The seq to stream after, from "<run>-<seq>": 0 when nothing is
    asked, or it's another run's (the server restarted since)."""
    run, _, seq = asked.rpartition("-")
    if run != logs.RUN:
        return 0
    try:
        return max(0, int(seq))
    except ValueError:
        return 0


class Server(ThreadingHTTPServer):
    """The daemon's HTTP server: threads that don't hold up an exit, and
    errors to the log rather than a bare traceback on stderr."""

    daemon_threads = True

    @override
    def handle_error(self, request, client_address):
        # Reached only for what Handler._guarded doesn't catch: a client
        # that hangs up mid-request, mostly, and the 1 Hz polls make that
        # routine (closing the window). Not worth a traceback.
        e = sys.exc_info()[1]
        if isinstance(e, (BrokenPipeError, ConnectionResetError)):
            log.debug("client %s hung up", client_address[0])
        else:
            log.exception("request from %s failed", client_address[0])


def unit_active(name: str = "hydroc-server") -> bool | None:
    """Is the systemd unit running? None when systemctl can't say."""
    import subprocess
    try:
        r = subprocess.run(("systemctl", "is-active", "--quiet", name),
                           timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.returncode == 0


def why_bind_failed(e: OSError, host: str, port: int) -> str:
    """What to tell someone whose daemon couldn't take its port: who has it
    and what to do instead, not an errno."""
    if e.errno == errno.EADDRINUSE:
        if unit_active():
            return (f"{host}:{port} is taken: hydroc-server.service is already "
                    "running, and it is the daemon the app talks to. Don't "
                    "start a second copy -- restart that one with `sudo "
                    "systemctl restart hydroc-server` and follow it with "
                    "`journalctl -u hydroc-server -f`.")
        return (f"{host}:{port} is taken by another process (`sudo ss -ltnp "
                f"'sport = :{port}'` names it). A copy of this daemon "
                "started by hand is the usual one.")
    if e.errno == errno.EACCES:
        return f"not allowed to bind {host}:{port}: {e.strerror}"
    return f"can't listen on {host}:{port}: {e.strerror or e}"


def banner() -> None:
    """Who is starting: the build, the privileges, the machine and what it
    can do, and the files that steer it. The first thing to read in a
    report, and every line of it was once a question asked after the fact."""
    log.info("HydroControl daemon %s, pid %d, Python %s",
             version.build_id(), os.getpid(), sys.version.split()[0])
    if os.geteuid() != 0:
        log.warning("not root: EC values and every write are unavailable")
    try:
        m = machine.summary()
    except Exception:                                       # noqa: BLE001
        log.exception("machine identification failed")
        return
    if not m["identified"]:
        log.warning("machine not identified, so read-only: %s", m["why"])
    else:
        log.info("machine: %s (%s), %s", m["name"], m["key"], m["why"])
    if m.get("error"):
        log.warning("machine: %s", m["error"])
    fw = m.get("firmware") or {}
    if fw.get("status"):
        log.info("firmware: EC %s, BIOS %s -- %s%s", fw.get("ec"), fw.get("bios"),
                 fw["status"], f" ({fw['note']})" if fw.get("note") else "")
    for cap, src in m["capabilities"].items():
        log.info("can: %s (%s)", cap, src)
    for cap, why in m["unavailable"].items():
        log.debug("can't: %s -- %s", cap, why)
    try:
        _, path = load_profile()
        log.info("profile: %s", path)
    except SystemExit as e:
        log.error("profile unreadable: %s -- changes will fail until it's "
                  "fixed or removed", e.code)


def _thread_died(args) -> None:
    """A background thread that ends on an exception says so: the default
    hook prints to stderr unformatted, and drops SystemExit altogether."""
    log.error("thread %s died: %s: %s",
              args.thread.name if args.thread else "?",
              args.exc_type.__name__, args.exc_value,
              exc_info=(args.exc_type, args.exc_value, args.exc_traceback))


_services = Services()
_gate = FirmwareGate(machine.current)


def _apply_saved(reason: str):
    """The saved profile into the hardware, through this process's own
    Hardware, so it takes the same EC lock as everything else here."""
    profile, src = load_profile()
    return apply_saved(_hw, profile, src, reason)


def _subscribe() -> None:
    """What the server itself follows: the cooling and the power source."""
    events.hub.add(battery_events.power_source, lpp_events.cooling)
    lpp_events.cooling.subscribe(_on_cooling)
    battery_events.power_source.subscribe(_on_power_source)
    events.hub.on_start(lambda: follow_cooling(None, cooling_now()))


def _watch_fan_curves() -> None:
    """Read the machine's fan curves on the hub's worker at start and on
    waking, ahead of the saved settings being put back. No request waits on
    that read: until it's done the curves are "reading"
    (hydroc.performance.fanstate)."""
    m = machine.get()
    if m is not None and m.supports("fan_curve"):
        _hw.fan_state.watch(events.hub, m.current_fan_curves)


def add_services(services: Services) -> None:
    """Everything this process runs, in the order it starts. What
    subscribes to the events hub comes before it, so it's subscribed
    when the hub first reads."""
    services.add(
        Simple("fan-curves", _watch_fan_curves),
        ApplyService(events.hub, _apply_saved),
        Simple("tokens", _tokens.start, _tokens.stop),
        Simple("profile-button", _button.start, _button.stop),
        Simple("lock-keys", _sessions.start, _sessions.stop),
        Simple("presets", _subscribe),
        Simple("power", lambda: _power.start(events.hub)),
        _dock,
        Simple("events", events.hub.start, events.hub._stop_monitor, events.hub.status),
    )


def main() -> int:
    logs.setup(verbose="--verbose" in sys.argv)
    threading.excepthook = _thread_died
    if not os.path.isdir(UI_DIR):
        log.error("UI not found at %s", UI_DIR)
        return 1
    banner()
    # Bind before starting anything: a second copy that can't listen must
    # not also rewrite the token or grab the profile button.
    try:
        srv = Server((HOST, PORT), Handler)
    except OSError as e:
        log.error("%s", why_bind_failed(e, HOST, PORT))
        return 1

    def _terminate(signum, _frame):
        raise SystemExit(f"signal {signal.Signals(signum).name}")
    signal.signal(signal.SIGTERM, _terminate)      # systemctl stop

    add_services(_services)
    # The app's token first, so the window can answer the gate; the rest
    # once the gate opens (at once, on measured firmware).
    _services.start(names={"tokens"})
    _gate.start(_services.start)
    log.info("listening on http://%s:%d (loopback only)", *srv.server_address[:2])
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        log.info("stopped (Ctrl-C)")
    except SystemExit as e:
        log.info("stopped (%s)", e.code)
    finally:
        srv.server_close()
        _services.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
