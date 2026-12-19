# SPDX-License-Identifier: MIT
"""
engine.performance.service — presets and the machine's modes, put in force.

What the routes about presets do, what the profile button does, and what
the dock coming or going and the machine changing power source do to the
preset in force, in one place: so every path changes the machine the same
way, none a second, subtly different one. It reads and writes the hardware
and the saved profile it's given, and asks which cooling is in force.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from engine.core import machine
from engine.core.hardware import Hardware
from engine.dock.events import AIR
from engine.dock.profile_service import DockProfiles
from engine.fans import profiles as fanprofiles
from engine.fans.service import FanService
from engine.performance import modes as nativemode
from engine.performance import power, presets, tools
from engine.support import notify
from engine.support.logs import log_changes

log = logging.getLogger("openchassis.presets")

Reply = tuple[dict, int]


class PresetService:
    """The presets and modes: `hw` writes the machine; `load` and `save`
    read and keep the saved profile; `fans` and `dock` put a preset's fan
    and dock profiles in force; `cooling_now` is the cooling in force and
    `coolings` every one the machine can be in (records with an `id` and a
    `name`); `power_now` is the power source, None if unknown. `seq` counts the presets put in force since start, so an open
    window sees a change made elsewhere."""

    def __init__(self, *, hw: Hardware, load: Callable[[], tuple[dict, str | None]],
                 update: Callable[[Callable[[dict], dict]], object], fans: FanService,
                 dock: DockProfiles | None = None,
                 cooling_now: Callable[[], str], coolings: Callable[[], list],
                 power_now: Callable[[], str | None] = lambda: None) -> None:
        self._hw = hw
        self._power_now = power_now
        self._load = load
        self._update = update
        self._fans = fans
        self._dock = dock
        self._cooling_now = cooling_now
        self._coolings = coolings
        self.seq = 0

    # -- what the app is told ----------------------------------------------

    def reply(self, m, profile: dict, state: dict) -> dict:
        """What every reply about presets carries."""
        c = self._cooling_now()
        return {"applied": presets.match(m, profile, state, c),
                "presets": presets.describe(m, profile, c, [k.id for k in self._coolings()]),
                "on_power": presets.on_power(profile)}

    def listing(self) -> dict:
        """GET /api/presets: the presets, the coolings, what's in force as
        a preset (the base a new one starts from, and what Custom shows),
        and the machine's own modes, which hand control to the EC, with
        the power source each is refused on and the one in use now."""
        state = self._hw.read_state()
        profile, _ = self._load()
        m = machine.get()
        now = presets.current(m, profile, state, self._cooling_now())
        return {**self.reply(m, profile, state),
                "cooling": {"now": self._cooling_now(),
                            "kinds": [{"id": k.id, "label": k.label, "icon": k.icon,
                                       "name": k.name} for k in self._coolings()]},
                "current": {"base": now.base,
                            **{k: getattr(now, k)
                               for k in (*presets.SETTINGS, *presets.CHOICES)}},
                "tools": tools.offered(),
                "native": nativemode.describe(m),
                "native_active": state.get("native_mode"),
                "power_now": self._power_now()}

    # -- putting one in force ----------------------------------------------

    def apply(self, pid: str, cooling: str | None = None, cause: str = "chosen in the app") -> dict:
        """Put a preset in force and record it as intent: its mode, then its
        CPU and GPU power and its fan profile, each the preset's or handed
        back to the system, with the settings for `cooling` (else the
        cooling in force); then, in a dock's cooling, its dock profile.
        Fan boost is the user's own, written again after the mode, which
        may have reset it. `cause`: why, for the log."""
        m = machine.get()
        profile, _ = self._load()
        cooling = cooling or self._cooling_now()
        p = presets.find(m, profile, pid, cooling)
        if p is None:
            log.warning("preset %s: unknown, not put in force (%s)", pid, cause)
            return {"ok": False, "error": f"unknown preset {pid!r}"}
        if why := nativemode.refusal(m, p.base, self._power_now()):
            log.warning("preset %s: not put in force (%s): %s", p.id, cause, why)
            return {"ok": False, "error": why}
        log.info("preset %s -> %s (%s): %s", profile.get(presets.LAST_KEY) or "none",
                 p.id, cooling, cause)
        settings = {**power.carried(profile), **presets.settings_for(m, p),
                    **self._fans.settings(profile, p.fan_profile, cooling)}
        for key, switch in presets.SETTINGS.items():
            if settings.get(switch):
                settings.pop(key, None)        # the system's: none of ours with it
        if settings.get("fan_curve_system"):
            settings = {k: v for k, v in settings.items() if not k.startswith("fan_curve_")
                        or k == "fan_curve_system"}
        if profile.get("fan_boost") is not None:
            settings["fan_boost"] = profile["fan_boost"]
        # Against the profile it replaces, so a group handed back is released.
        changes = self._hw.apply(settings, previous=profile)
        log_changes(log, f"preset {p.label} ({cooling})", changes)
        self.seq += 1
        self._notify(p, cooling, [c for c in changes if not c.ok])
        failed = {c.setting for c in changes if not c.ok}
        # A tool that failed is still the preset's: kept, to run again at
        # boot and to show what it said beside it.
        def recorded(now: dict) -> dict:
            self._record(now, settings, failed - set(tools.TOOLS))
            self._record_fans(now, p.fan_profile, failed)
            now[presets.LAST_KEY] = p.id
            return presets.activate(now, p)

        self._keep_quietly(recorded)
        if cooling != AIR.id and self._dock is not None:
            self._dock.put(p.dock_profile)
        profile, _ = self._load()              # as kept, the dock profile in force too
        state = self._hw.read_state()
        return {"ok": not failed, "preset": p.id, "cooling": cooling,
                **self.reply(m, profile, state),
                "changes": [c.__dict__ for c in changes], "state": state}

    def _record(self, profile: dict, settings: dict, failed: set) -> None:
        """What the hardware took, as it holds it, into `profile`."""
        for k, v in self._hw.normalize(settings).items():
            if k not in failed:
                profile[k] = v

    @staticmethod
    def _record_fans(profile: dict, name: str | None, failed: set) -> None:
        """The fan profile put in force, as the one last put in force."""
        if any(k.startswith("fan_curve_") for k in failed):
            return
        if name is None or profile.get("fan_curve_system") is not False:
            profile.pop(fanprofiles.LAST_KEY, None)
        else:
            profile[fanprofiles.LAST_KEY] = name

    def _notify(self, p, cooling: str, bad: list) -> None:
        title = self._title(p, cooling)
        if bad:
            notify.notify(f"Preset {title}: not all of it took",
                          "; ".join(f"{c.setting}: {c.error}" for c in bad))
        else:
            notify.notify(f"Preset {title} applied")

    def _title(self, p, cooling: str) -> str:
        """A preset as a notification names it: with the cooling, if the
        machine has more than one."""
        kinds = self._coolings()
        if len(kinds) < 2:
            return p.name
        c = next((k for k in kinds if k.id == cooling), None)
        return f"{p.name} ({c.name})" if c else p.name

    def apply_native(self, name: str, boost: bool | None = None) -> dict:
        """Hand the machine to the EC in one of its own modes.

        `boost` rides along, so selecting a mode and setting boost is one
        reconcile. Left None, the saved setting is put back after the mode,
        which may have cleared it, as are the power limits and fan curves
        taken from the system: the firmware resets what the mode sets."""
        if why := nativemode.refusal(machine.get(), name, self._power_now()):
            log.warning("mode %s: not put in force: %s", name, why)
            return {"ok": False, "error": why}
        profile, _ = self._load()
        settings = {"native_mode": name, **power.carried(profile)}
        if boost is not None:
            settings["fan_boost"] = bool(boost)
        elif profile.get("fan_boost") is not None:
            settings["fan_boost"] = profile["fan_boost"]
        changes = self._hw.apply(settings)
        log_changes(log, f"mode {name}", changes)
        failed = {c.setting for c in changes if not c.ok}
        took = {} if "native_mode" in failed else {"native_mode": name}
        if boost is not None and "fan_boost" not in failed:
            took["fan_boost"] = bool(boost)
        self._keep_quietly(lambda now: {**now, **took})
        state = self._hw.read_state()
        return {"ok": not failed, "native_mode": name,
                "active": state.get("native_mode"),
                "boost": state.get("fan_boost"),
                "changes": [c.__dict__ for c in changes], "state": state}

    # -- the user's presets --------------------------------------------------

    def edit(self, op: str, payload: dict) -> Reply:
        """The user's presets: save, rename, delete; activate, which makes
        any preset its mode's active one; and on-power, which names the
        preset a change to mains or battery puts in force. Only the profile
        changes; nothing is applied."""
        m = machine.get()
        done: dict = {"id": payload.get("id")}

        def edited(profile: dict) -> dict:
            profile, done["id"] = self._edited(m, profile, op, payload)
            done["profile"] = profile
            return profile

        try:
            self._update(edited)
        except presets.PresetError as e:
            return {"ok": False, "error": str(e)}, 400
        except OSError as e:
            return {"ok": False, "error": str(e)}, 500
        log.info("preset %s: %s", op, done["id"])
        return {"ok": True, "id": done["id"],
                **self.reply(m, done["profile"], self._hw.read_state())}, 200

    def _edited(self, m, profile: dict, op: str, payload: dict) -> tuple[dict, str | None]:
        """`profile` with `op` done, and the id of the preset it was done
        to. PresetError if it can't be."""
        pid = payload.get("id")
        if op == "save":
            return self._saved(m, profile, payload)
        if op == "activate":
            p = presets.find(m, profile, pid or "")
            if p is None:
                raise presets.PresetError(f"unknown preset {pid!r}")
            return presets.activate(profile, p), pid
        if op == "rename":
            return presets.rename(m, profile, pid, payload.get("name")), pid
        if op == "on-power":
            return presets.set_on_power(m, profile, payload.get("source"), pid), pid
        return presets.delete(profile, pid), pid

    def _saved(self, m, profile: dict, payload: dict) -> tuple[dict, str]:
        """A preset saved, and its id. The coolings it's for: `variants`,
        {cooling: settings}, each its own; else those given (or in force)
        for `cooling` if named; else, for the settings in force, the
        cooling in force when updating a preset and every cooling for a
        new one; else every cooling."""
        kinds = [k.id for k in self._coolings()]
        pid, cooling = payload.get("id"), payload.get("cooling")
        if cooling is not None and cooling not in kinds:
            raise presets.PresetError(f"{cooling!r} isn't a cooling this machine has")
        variants = payload.get("variants")
        if variants is not None and (not isinstance(variants, dict)
                                     or not set(variants) <= set(kinds)):
            raise presets.PresetError(f"variants: expected some of {kinds}")
        keys = (*presets.SETTINGS, *presets.CHOICES)
        if "base" in payload:
            base = payload.get("base")
            given = {k: payload.get(k) for k in keys}
        else:
            now = presets.current(m, profile, self._hw.read_state(), self._cooling_now())
            base, given = now.base, {k: getattr(now, k) for k in keys}
            if pid is not None and cooling is None:
                cooling = self._cooling_now()
        profile, p = presets.save(m, profile, payload.get("name"), base,
                                  pid=pid, cooling=cooling, coolings=kinds,
                                  variants=variants, **given)
        self._check_named(m, profile, p.id, kinds)
        if "base" not in payload:              # it is what's in force
            profile[presets.LAST_KEY] = p.id
            profile = presets.activate(profile, p)
        return profile, p.id

    def _check_named(self, m, profile: dict, pid: str, kinds: list[str]) -> None:
        """PresetError if preset `pid` names a fan profile its cooling
        hasn't, or a dock profile there isn't."""
        fans = self._fans.status_of(profile)
        docks = {p["name"] for p in self._dock.reply(profile)["profiles"]} \
            if self._dock is not None else set()
        for c in kinds:
            p = presets.find(m, profile, pid, c)
            names = {q["name"] for q in (fans.get("by_cooling") or {}).get(c, [])}
            if p.fan_profile is not None and p.fan_profile not in names:
                raise presets.PresetError(f"there's no fan profile {p.fan_profile!r} for {c}")
            if p.dock_profile is not None and p.dock_profile not in docks:
                raise presets.PresetError(f"there's no dock profile {p.dock_profile!r}")

    # -- what moves the preset in force ------------------------------------

    def cycle(self) -> None:
        """The profile button: the next preset in force, the machine's own
        and then the user's, round again. From live hardware rather than a
        remembered name, so a press after the firmware changed the mode on
        its own moves on from where the machine actually is."""
        m = machine.get()
        profile, _ = self._load()
        mode = presets.current(m, profile, self._hw.read_state(), self._cooling_now()).base
        nxt = presets.next_in_cycle(m, profile, mode, self._power_now())
        if nxt is None:
            log.info("profile button: this machine has no modes to cycle")
            return
        self.apply(nxt, cause=f"profile button, from mode {mode}")

    def follow_cooling(self, was: str | None, now: str, why: str = "") -> None:
        """The dock connected or not: the settings for the new cooling of
        the preset that was running, fans and dock included, else of the
        one active in the mode in force. `was` None is the state at start:
        only what was left running by another cooling's settings is moved.
        `why`: what made the cooling read, for the log."""
        m = machine.get()
        if m is None:
            return
        cause = _cause(f"cooling {was} -> {now}" if was else f"cooling {now} at start", why)
        profile, _ = self._load()
        pid = presets.to_follow(m, profile, self._hw.read_state(), was, now,
                                [k.id for k in self._coolings()])
        if pid is None:
            log.info("%s: the preset running already fits", cause)
            return
        self.apply(pid, cooling=now, cause=cause)

    def follow_power(self, was: str | None, now: str | None, why: str = "") -> None:
        """Mains, USB-C or battery changed: the preset named for the new source,
        in the cooling in force. None named, the one running stays.

        The source is remembered in the profile, so at start (`was` None) a
        change made while the service wasn't running (shut down plugged in,
        booted on battery) is followed too; the same source, or none seen
        before, is no change. `why`: what made the source read."""
        m = machine.get()
        if now is None or m is None:
            return
        profile, _ = self._load()
        seen = profile.get(presets.POWER_SEEN_KEY)
        if seen != now:
            self._keep_quietly(lambda kept: {**kept, presets.POWER_SEEN_KEY: now})
        if was is None:
            if seen not in presets.SOURCES or seen == now:
                return
            was, why = seen, "changed while the service wasn't running"
        cause = _cause(f"power {was} -> {now}", why)
        pid = presets.for_power(m, profile, now)
        if pid is None:
            log.info("%s: no preset named for %s, the one running stays", cause, now)
            return
        self.apply(pid, cause=cause)

    def _keep_quietly(self, change: Callable[[dict], dict]) -> None:
        """Change the profile; a failure is logged, not raised: the hardware
        has already changed, and the reply should say what it did."""
        try:
            self._update(change)
        except OSError as e:
            log.warning("the profile was not saved: %s", e)


def _cause(what: str, why: str) -> str:
    """A transition's cause for the log: what changed, and what told us."""
    return f"{what} ({why})" if why else what
