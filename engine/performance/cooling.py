# SPDX-License-Identifier: MIT
"""
engine.performance.cooling — the fan and dock profiles presets name.

A preset names, for each cooling, the fan profile and dock profile that
cool it (engine.performance.presets). The profiles are kept on their own
(engine.fans.profiles, engine.dock.profiles), and know nothing of presets:
what follows a profile's rename or delete through the presets is here.

A fan profile belongs to one cooling, so only that cooling's settings can
name it. A dock profile is the dock's, named by any dock cooling's.
"""

from __future__ import annotations

from engine.dock.events import AIR
from engine.performance import presets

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
