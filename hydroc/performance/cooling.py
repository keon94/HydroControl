# SPDX-License-Identifier: MIT
"""
hydroc.performance.cooling — the fan and dock profiles presets name.

A preset names, for each cooling, the fan profile and dock profile that
cool it (hydroc.performance.presets). The profiles are kept on their own
(hydroc.fans.profiles, hydroc.lpp.profiles), and know nothing of presets:
what follows a profile's rename or delete through the presets is here.

A fan profile belongs to one cooling, so only that cooling's settings can
name it. A dock profile is the dock's, named by any dock cooling's.
"""

from __future__ import annotations

from hydroc.fans import profiles as fanprofiles
from hydroc.lpp import curves
from hydroc.lpp import profiles as dockprofiles
from hydroc.lpp.events import AIR
from hydroc.lpp.models import DockCurves
from hydroc.performance import presets

UPGRADED_DOCK = "Saved"     # the dock's curves from before there were profiles


def _blocks(profile: dict):
    """(preset, cooling id, its settings there) for every cooling of every
    user preset."""
    for raw in profile.get(presets.KEY) or []:
        blocks = raw.get("cooling") if isinstance(raw, dict) else None
        if isinstance(blocks, dict):
            for c, block in blocks.items():
                if isinstance(block, dict):
                    yield raw, c, block


def _names_it(key: str, c: str, cooling: str | None) -> bool:
    """Can cooling `c`'s settings name a `key` profile of `cooling`?"""
    if key == presets.DOCK:
        return c != AIR.id
    return c == cooling


def users(profile: dict, key: str, name: str, cooling: str | None = None) -> list[str]:
    """The labels of the presets naming profile `name`: a fan profile of
    `cooling` (key presets.FAN), or a dock profile (presets.DOCK)."""
    return list(dict.fromkeys(str(raw.get("label") or raw.get("id"))
                              for raw, c, block in _blocks(profile)
                              if _names_it(key, c, cooling) and block.get(key) == name))


def renamed(profile: dict, key: str, old: str, new: str,
            cooling: str | None = None) -> dict:
    """`profile` with the presets naming profile `old` naming `new`."""
    out = []
    for raw in profile.get(presets.KEY) or []:
        blocks = raw.get("cooling") if isinstance(raw, dict) else None
        if isinstance(blocks, dict):
            raw = {**raw, "cooling": {
                c: ({**b, key: new} if isinstance(b, dict) and b.get(key) == old
                    and _names_it(key, c, cooling) else b)
                for c, b in blocks.items()}}
        out.append(raw)
    return {**profile, presets.KEY: out} if presets.KEY in profile else profile


def _name_in_presets(profile: dict, key: str, choose) -> dict:
    """Each user preset's settings in each cooling, without a `key`
    profile named, naming choose(cooling) if that's one."""
    out = []
    for raw in profile.get(presets.KEY) or []:
        blocks = raw.get("cooling") if isinstance(raw, dict) else None
        if isinstance(blocks, dict):
            blocks = {c: ({**b, key: name} if isinstance(b, dict) and key not in b
                          and (name := choose(c)) else b)
                      for c, b in blocks.items()}
            raw = {**raw, "cooling": blocks}
        out.append(raw)
    return {**profile, presets.KEY: out} if presets.KEY in profile else profile


def upgrade(profile: dict, coolings: list[str], *, adapter=None,
            dock_now: DockCurves | None = None) -> dict:
    """`profile` as kept before presets named what cools, upgraded so the
    machine keeps running as it did: the fan profiles split by cooling
    (fanprofiles.upgrade), each user preset naming the one chosen for its
    cooling; and the dock's curves, `dock_now`, if any weren't the
    system's, a dock profile each dock cooling of each user preset names.
    Unchanged if there's nothing to upgrade."""
    out = fanprofiles.upgrade(profile, coolings)
    chosen = out.pop(fanprofiles.LEGACY_FOR_KEY, None)
    if isinstance(chosen, dict):
        out = _name_in_presets(out, presets.FAN, lambda c: chosen.get(c))
    if adapter is not None and dock_now is not None and dock_now != DockCurves() \
            and dockprofiles.KEY not in out:
        out, name = dockprofiles.save(adapter, out, UPGRADED_DOCK,
                                      curves.as_dict(dock_now.fan),
                                      curves.as_dict(dock_now.pump))
        out = _name_in_presets(out, presets.DOCK, lambda c: name if c != AIR.id else None)
        out[dockprofiles.LAST_KEY] = name
    return out
