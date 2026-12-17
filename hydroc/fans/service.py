# SPDX-License-Identifier: MIT
"""
hydroc.fans.service — the user's fan profiles, kept and put in force.

What the routes about fan profiles do, and what the dock coming or going
does to the fans, in one place: so the HTTP route and the cooling event
put a profile in force the same way. It reads and writes the hardware and
the saved profile it's given, and asks which cooling is in force; it
holds no state of its own.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from hydroc.core import machine
from hydroc.core.hardware import Hardware
from hydroc.fans import profiles
from hydroc.fans.curves import CurveError
from hydroc.fans.status import fan_intent, fan_spec, fan_status
from hydroc.support import notify
from hydroc.support.logs import log_changes

log = logging.getLogger("hydroc.fans")

Reply = tuple[dict, int]


class FanService:
    """The user's fan profiles: `hw` writes the fans; `load` and `save`
    read and keep the saved profile; `cooling_now` is the cooling in
    force and `coolings` every one the machine can be in (records with an
    `id` and a `name`)."""

    def __init__(self, *, hw: Hardware, load: Callable[[], tuple[dict, str | None]],
                 save: Callable[[dict], object], cooling_now: Callable[[], str],
                 coolings: Callable[[], list]) -> None:
        self._hw = hw
        self._load = load
        self._save = save
        self._cooling_now = cooling_now
        self._coolings = coolings

    def reply(self, profile: dict) -> dict:
        """GET /api/fan, which every reply about fan profiles carries too:
        the curves, the profiles with their curves in each cooling, and
        which is in force by its curves in the cooling in force."""
        c, kinds = self._cooling_now(), self._coolings()
        out = fan_status(machine.get(), profile, self._hw.read_state(),
                         busy=self._hw.fan_state.phase, cooling=c,
                         coolings=[k.id for k in kinds])
        out["cooling"] = {"now": c, "kinds": [{"id": k.id, "name": k.name} for k in kinds]}
        spec, _ = fan_spec(machine.get())
        # The profile chosen for each cooling: put in force on going into it.
        out["chosen"] = ({k.id: profiles.chosen(spec, profile, k.id) for k in kinds}
                         if spec else {})
        return out

    def status(self) -> dict:
        """GET /api/fan, from the saved profile."""
        return self.reply(self._load()[0])

    def edit(self, op: str, payload: dict) -> Reply:
        """The user's named fan curves: save, rename (to `to`), delete,
        choose. Only the saved profile changes, never the fans.

        Saving: the curves for `cooling` (else the cooling in force); a new
        profile (`new`: refused if the name is taken) takes them in every
        cooling. Choosing: `name` is the profile for `cooling`, put in
        force when the machine goes into it."""
        spec, why = fan_spec(machine.get())
        if spec is None:
            return {"ok": False, "error": why or "no fan curves here"}, 400
        profile, _ = self._load()
        try:
            profile, name = self._edited(spec, profile, op, payload)
        except CurveError as e:
            return {"ok": False, "error": str(e)}, 400
        try:
            self._save(profile)
        except OSError as e:
            return {"ok": False, "error": str(e)}, 500
        log.info("fan profile %s: %s", op, name)
        return {"ok": True, "name": name, **self.reply(profile)}, 200

    def _edited(self, spec, profile: dict, op: str, payload: dict) -> tuple[dict, str]:
        """`profile` with `op` done, and the profile's name after it."""
        name = payload.get("name")
        if op == "save":
            cooling = self._cooling(payload.get("cooling") or self._cooling_now())
            profile, name = profiles.save(spec, profile, name, payload.get("curves"),
                                          cooling=cooling, coolings=self._ids(),
                                          new=bool(payload.get("new")))
            if cooling == self._cooling_now():
                # Named over another alike, as the one put in force last.
                profile[profiles.LAST_KEY] = name
        elif op == "choose":
            profile = profiles.choose(spec, profile, name,
                                      self._cooling(payload.get("cooling")))
        elif op == "rename":
            profile, name = profiles.rename(spec, profile, name, payload.get("to"))
        elif op == "delete":
            profile = profiles.delete(profile, name)
        else:
            raise CurveError(f"no such change to fan profiles: {op!r}")
        return profile, name

    def apply(self, name: str, cooling: str | None = None) -> Reply:
        """Put a fan profile's curves in force, those for `cooling` (else
        the cooling in force), taking the fans from the system if they were
        its, and record it as intent, as the one last put in force and as
        the one chosen for that cooling."""
        spec, why = fan_spec(machine.get())
        if spec is None:
            return {"ok": False, "error": why or "no fan curves here"}, 400
        profile, _ = self._load()
        cooling = cooling or self._cooling_now()
        curves = profiles.curves_of(spec, profile, name, cooling)
        if curves is None:
            return {"ok": False, "error": f"unknown fan profile {name!r}"}, 400
        settings = {"fan_curve_system": False,
                    **{f"fan_curve_{f}": pts for f, pts in curves.items()}}
        changes = self._hw.apply(settings, previous=profile)
        log_changes(log, f"fan profile {name} ({cooling})", changes)
        bad = [c for c in changes if not c.ok]
        if bad:
            notify.notify(f"Fan profile {name}: not all of it took",
                          "; ".join(f"{c.setting}: {c.error}" for c in bad))
        failed = {c.setting for c in bad}
        for k, v in self._hw.normalize(settings).items():
            if k not in failed:
                profile[k] = v
        profile[profiles.LAST_KEY] = name
        profile = profiles.choose(spec, profile, name, cooling)
        self._save_quietly(profile)
        return {"ok": not failed, "name": name, "applied_cooling": cooling,
                "changes": [c.__dict__ for c in changes], **self.reply(profile)}, 200

    def follow(self, was: str | None, now: str) -> None:
        """The dock connected or not: put in force the curves for the new
        cooling of the fan profile running (profiles.to_follow). Curves of
        no profile, or the fans the system's, are left as they are."""
        spec, _ = fan_spec(machine.get())
        if spec is None:
            return
        profile, _ = self._load()
        name = profiles.to_follow(spec, profile, fan_intent(spec, profile),
                                  was=was, now=now, coolings=self._ids())
        if name is None:
            log.info("cooling %s: the fans stay as they are", now)
            return
        log.info("cooling %s -> %s: fan profile %s", was, now, name)
        self.apply(name, cooling=now)

    def _ids(self) -> list[str]:
        return [k.id for k in self._coolings()]

    def _cooling(self, cooling) -> str:
        """`cooling`, if the machine can be in it; else CurveError."""
        if cooling not in self._ids():
            raise CurveError(f"{cooling!r} isn't a cooling this machine has")
        return cooling

    def _save_quietly(self, profile: dict) -> None:
        """Save; a failure is logged, not raised: the fans have already
        changed, and the reply should say what was done."""
        try:
            self._save(profile)
        except OSError as e:
            log.warning("the profile was not saved: %s", e)
