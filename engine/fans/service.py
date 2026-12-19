# SPDX-License-Identifier: MIT
"""
engine.fans.service — the user's fan profiles, kept, and put in force.

What the routes about fan profiles do, and what a preset puts in force for
the fans, in one place. Profiles are made and changed here; which is in
force is the preset's to say (engine.performance.presets), so the only
write here of its own is a save of the profile in force: the change is
seen at once. It reads and writes the hardware and the saved profile it's
given, and asks which cooling is in force; it holds no state of its own.

Presets name profiles, and this knows nothing of presets: `refs`
(engine.core.models.ProfileRefs) says which name one, and renames it in them.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from engine.core import machine
from engine.core.hardware import Hardware
from engine.core.models import NO_REFS, ProfileRefs
from engine.fans import profiles
from engine.fans.curves import CurveError
from engine.fans.status import fan_spec, fan_status
from engine.support import notify
from engine.support.logs import log_changes

log = logging.getLogger("openchassis.fans")

Reply = tuple[dict, int]


class FanService:
    """The user's fan profiles: `hw` writes the fans; `load` and `save`
    read and keep the saved profile; `cooling_now` is the cooling in
    force and `coolings` every one the machine can be in (records with an
    `id` and a `name`); `refs`, what names a profile."""

    def __init__(self, *, hw: Hardware, load: Callable[[], tuple[dict, str | None]],
                 update: Callable[[Callable[[dict], dict]], object], cooling_now: Callable[[], str],
                 coolings: Callable[[], list], refs: ProfileRefs = NO_REFS) -> None:
        self._hw = hw
        self._load = load
        self._update = update
        self._cooling_now = cooling_now
        self._coolings = coolings
        self.refs = refs

    def reply(self, profile: dict) -> dict:
        """GET /api/fan, which every reply about fan profiles carries too:
        the curves, each cooling's profiles, and which is in force by its
        curves in the cooling in force."""
        c, kinds = self._cooling_now(), self._coolings()
        out = fan_status(machine.get(), profile, self._hw.read_state(),
                         busy=self._hw.fan_state.phase, cooling=c,
                         coolings=[k.id for k in kinds])
        out["cooling"] = {"now": c, "kinds": [{"id": k.id, "name": k.name} for k in kinds]}
        return out

    def status(self) -> dict:
        """GET /api/fan, from the saved profile."""
        return self.reply(self._load()[0])

    def status_of(self, profile: dict) -> dict:
        """GET /api/fan for `profile`, without reading the hardware."""
        return fan_status(machine.get(), profile, {},
                          coolings=[k.id for k in self._coolings()])

    def edit(self, op: str, payload: dict) -> Reply:
        """The user's fan profiles in a cooling (`cooling`, else the one in
        force): save, rename (to `to`), delete. Saving the profile in force
        writes it to the fans too; nothing else does. A profile a preset
        names can't be deleted."""
        spec, why = fan_spec(machine.get())
        if spec is None:
            return {"ok": False, "error": why or "no fan curves here"}, 400
        done: dict = {}

        def edited(profile: dict) -> dict:
            cooling = self._cooling(payload.get("cooling") or self._cooling_now())
            profile, done["name"] = self._edited(spec, profile, op, payload, cooling)
            done["cooling"], done["profile"] = cooling, profile
            return profile

        try:
            self._update(edited)
        except CurveError as e:
            return {"ok": False, "error": str(e)}, 400
        except OSError as e:
            return {"ok": False, "error": str(e)}, 500
        profile, name, cooling = done["profile"], done["name"], done["cooling"]
        log.info("fan profile %s: %s (%s)", op, name, cooling)
        out = {"ok": True, "name": name, "cooling_edited": cooling}
        if op == "save" and self._in_force(profile, name, cooling):
            out["live"] = self._put(name, cooling)
            profile, _ = self._load()
        return {**out, **self.reply(profile)}, 200

    def _edited(self, spec, profile: dict, op: str, payload: dict,
                cooling: str) -> tuple[dict, str]:
        """`profile` with `op` done, and the profile's name after it."""
        name = payload.get("name")
        if op == "save":
            return profiles.save(spec, profile, name, payload.get("curves"),
                                 cooling=cooling, new=bool(payload.get("new")))
        if op == "rename":
            profile, to = profiles.rename(spec, profile, name, payload.get("to"),
                                          cooling=cooling)
            return self.refs.renamed(profile, name, to, cooling), to
        if op == "delete":
            using = self.refs.users(profile, name, cooling)
            if using:
                raise CurveError(f"{name!r} is the fan profile of {', '.join(using)}: "
                                 f"pick another there first")
            out = profiles.delete(profile, name, cooling=cooling)
            if self._in_force(profile, name, cooling):
                out.pop(profiles.LAST_KEY, None)
            return out, name
        raise CurveError(f"no such change to fan profiles: {op!r}")

    def _in_force(self, profile: dict, name: str, cooling: str) -> bool:
        return (cooling == self._cooling_now() and profile.get("fan_curve_system") is False
                and profile.get(profiles.LAST_KEY) == name)

    def settings(self, profile: dict, name: str | None, cooling: str) -> dict:
        """The settings that put fan profile `name` of `cooling` in force;
        None, or one that isn't there, hands the fans to the system. Empty
        on a machine without fan curves."""
        spec, _ = fan_spec(machine.get())
        if spec is None:
            return {}
        curves = None if name is None else profiles.curves_of(spec, profile, name, cooling)
        if curves is None:
            if name is not None:
                log.warning("fan profile %r isn't one of %s's: the fans go to the system",
                            name, cooling)
            return {"fan_curve_system": True}
        return {"fan_curve_system": False,
                **{f"fan_curve_{f}": pts for f, pts in curves.items()}}

    def _put(self, name: str, cooling: str) -> bool:
        """Write a fan profile's curves and keep them as intent: the profile
        in force, saved with a change. Whether all of it took."""
        profile, _ = self._load()
        settings = self.settings(profile, name, cooling)
        changes = self._hw.apply(settings, previous=profile)
        log_changes(log, f"fan profile {name} ({cooling})", changes)
        bad = [c for c in changes if not c.ok]
        if bad:
            notify.notify(f"Fan profile {name}: not all of it took",
                          "; ".join(f"{c.setting}: {c.error}" for c in bad))
        failed = {c.setting for c in bad}
        took = {k: v for k, v in self._hw.normalize(settings).items() if k not in failed}
        self._keep_quietly(lambda now: {**now, **took})
        return not failed

    def _cooling(self, cooling) -> str:
        """`cooling`, if the machine can be in it; else CurveError."""
        if cooling not in [k.id for k in self._coolings()]:
            raise CurveError(f"{cooling!r} isn't a cooling this machine has")
        return cooling

    def _keep_quietly(self, change: Callable[[dict], dict]) -> None:
        """Change the profile; a failure is logged, not raised: the fans
        have already changed, and the reply should say what was done."""
        try:
            self._update(change)
        except OSError as e:
            log.warning("the profile was not saved: %s", e)
