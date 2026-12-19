# SPDX-License-Identifier: MIT
"""
engine.dock.profile_service — the dock profiles, kept, and sent to the dock.

What the routes about dock profiles do, and what a preset puts in force
for the dock, in one place. Profiles are made and changed here; which is
in force is the preset's to say, so the only send of its own is a save of
the profile in force: the change is seen at once. The dock's link
(engine.dock.service) follows what it's sent, connected or not: it's
intent, in force on the next connect.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from engine.core.models import NO_REFS, ProfileRefs
from engine.dock import curves, profiles
from engine.dock.curves import CurveError

log = logging.getLogger("openchassis.dock")

Reply = tuple[dict, int]


class DockProfiles:
    """`adapter` is the machine's dock (None: it has none); `load` and
    `save` read and keep the saved profile; `send` is one request to the
    dock's link; `refs`, what names a profile."""

    def __init__(self, *, adapter: Callable[[], object | None],
                 load: Callable[[], tuple[dict, str | None]],
                 update: Callable[[Callable[[dict], dict]], object], send: Callable[[dict], dict],
                 refs: ProfileRefs = NO_REFS) -> None:
        self._adapter = adapter
        self._load = load
        self._update = update
        self._send = send
        self.refs = refs

    def reply(self, profile: dict) -> dict:
        """GET /api/dock/profiles: the profiles, the one last sent to the
        dock, and the limits a curve is made within."""
        a = self._adapter()
        if a is None:
            return {"supported": False, "profiles": [], "in_force": None}
        return {"supported": True, "profiles": profiles.profiles(a, profile),
                "in_force": profile.get(profiles.LAST_KEY) or profiles.SYSTEM,
                "fan_range": list(a.fan_range), "pump_modes": list(a.pump_modes),
                "pump_off": a.pump_off}

    def status(self) -> dict:
        return self.reply(self._load()[0])

    def edit(self, op: str, payload: dict) -> Reply:
        """Save ({name, fan, pump, new}), rename ({name, to}) or delete
        ({name}) one of the user's. Saving the one in force sends it to the
        dock too. One a preset names can't be deleted."""
        a = self._adapter()
        if a is None:
            return {"ok": False, "error": "this machine has no dock in config/"}, 400
        done: dict = {}

        def edited(profile: dict) -> dict:
            done["profile"], done["name"] = self._edited(a, profile, op, payload)
            return done["profile"]

        try:
            self._update(edited)
        except CurveError as e:
            return {"ok": False, "error": str(e)}, 400
        except OSError as e:
            return {"ok": False, "error": str(e)}, 500
        profile, name = done["profile"], done["name"]
        log.info("dock profile %s: %s", op, name)
        out = {"ok": True, "name": name}
        if op == "save" and profile.get(profiles.LAST_KEY) == name:
            out["live"] = self.put(name)
            profile, _ = self._load()
        return {**out, **self.reply(profile)}, 200

    def _edited(self, a, profile: dict, op: str, payload: dict) -> tuple[dict, str]:
        name = payload.get("name")
        if op == "save":
            return profiles.save(a, profile, name, payload.get("fan"), payload.get("pump"),
                                 new=bool(payload.get("new")))
        if op == "rename":
            profile, to = profiles.rename(profile, name, payload.get("to"))
            return self.refs.renamed(profile, name, to, None), to
        if op == "delete":
            using = self.refs.users(profile, name, None)
            if using:
                raise CurveError(f"{name!r} is the dock profile of {', '.join(using)}: "
                                 f"pick another there first")
            return profiles.delete(profile, name), name
        raise CurveError(f"no such change to dock profiles: {op!r}")

    def put(self, name: str | None) -> bool:
        """Send dock profile `name` (None: the system's) to the dock's link,
        and keep it as the one in force. One that isn't there is the
        system's. Whether the link took it."""
        a = self._adapter()
        if a is None:
            return False
        profile, _ = self._load()
        c = profiles.curves_of(a, profile, name)
        if c is None:
            log.warning("dock profile %r isn't one: the dock goes to the system", name)
            name, c = None, profiles.curves_of(a, profile, None)
        reply = self._send({"op": "curves", "fan": curves.as_dict(c.fan),
                            "pump": curves.as_dict(c.pump)})
        if not reply.get("ok"):
            log.warning("dock profile %s not sent: %s", name or profiles.SYSTEM,
                        reply.get("error") or reply.get("why") or "the dock's link isn't running")
            return False
        log.info("dock profile %s in force", name or profiles.SYSTEM)
        def in_force(kept: dict) -> dict:
            if name is None or name == profiles.SYSTEM:
                kept.pop(profiles.LAST_KEY, None)
            else:
                kept[profiles.LAST_KEY] = name
            return kept

        try:
            self._update(in_force)
        except OSError as e:
            log.warning("the profile was not saved: %s", e)
        return True
