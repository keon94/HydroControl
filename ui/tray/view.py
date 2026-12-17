# SPDX-License-Identifier: MIT
"""
ui.tray.view — what the tray shows, from what the daemon serves: the
tooltip from /api/stats's rows, the menu from /api/presets and
/api/stats/catalog. Plain functions of their inputs; what a click does is
handed in (Actions).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from html import escape

from ui.tray.models import CHECKMARK, RADIO, SEPARATOR, MenuItem

APP = "HydroControl"
NOT_RUNNING = "the service isn't running"
POWER_NAMES = {"ac": "the power brick", "usbc": "USB-C", "battery": "battery"}


@dataclass(frozen=True)
class Actions:
    """What the menu's entries do."""
    open_app: Callable[[], None]
    set_preset: Callable[[str], None]
    toggle_stat: Callable[[str], None]
    quit: Callable[[], None]


def running(listing: dict | None) -> str:
    """The preset in force, with the cooling if the machine has more than
    one; Custom when what's set matches none."""
    if not listing:
        return NOT_RUNNING
    p = next((p for p in listing.get("presets", []) if p["id"] == listing.get("applied")), None)
    name = p["name"] if p else "Custom"
    cooling = listing.get("cooling") or {}
    kinds = cooling.get("kinds") or []
    c = next((k for k in kinds if k["id"] == cooling.get("now")), None)
    return f"{name} · {c['name']}" if c and len(kinds) > 1 else name


def tooltip(listing: dict | None, rows: list[dict] | None) -> tuple[str, str]:
    """The tooltip's title (plain) and body (markup): a line per section,
    its figures after its name."""
    title = f"{APP} — {running(listing)}"
    if rows is None:
        return title, ""
    lines, group = [], None
    for r in rows:
        part = f"{escape(r['label'])} {escape(r['text'])}"
        if r["group"] != group:
            group = r["group"]
            lines.append([f"<b>{escape(group)}</b>", part])
        else:
            lines[-1].append(part)
    return title, "<br/>".join(f"{ln[0]}  {' · '.join(ln[1:])}" for ln in lines)


def refusal(mode: dict, power: str | None) -> str:
    """Why a mode can't be put in force on the power source in use; ''."""
    if power and power in mode.get("refused_on", []):
        return f"not on {POWER_NAMES.get(power, power)}"
    return ""


def presets_menu(listing: dict, act: Actions) -> MenuItem:
    """Set preset ▸ a submenu per mode, its presets in it; a mode the
    firmware refuses on this power source greyed, saying why."""
    modes = []
    for mode in listing.get("native", []):
        mine = [p for p in listing.get("presets", []) if p.get("base") == mode["id"]]
        why = refusal(mode, listing.get("power_now"))
        kids = tuple(MenuItem(label=p["name"], toggle=RADIO, on=p["id"] == listing.get("applied"),
                              run=lambda pid=p["id"]: act.set_preset(pid))
                     for p in mine)
        modes.append(MenuItem(label=f"{mode['name']} — {why}" if why else mode["name"],
                              enabled=not why and bool(kids), children=kids))
    return MenuItem(label="Set preset", enabled=bool(modes), children=tuple(modes))


def stats_menu(catalog: list[dict], *, chosen: list[str], act: Actions) -> MenuItem:
    """Show stats ▸ a checkmark per figure, a section at a time."""
    kids: list[MenuItem] = []
    group = None
    for s in catalog:
        if group is not None and s["group"] != group:
            kids.append(SEPARATOR)
        group = s["group"]
        kids.append(MenuItem(label=f"{s['group']} · {s['label']}", toggle=CHECKMARK,
                             on=s["id"] in chosen,
                             run=lambda sid=s["id"]: act.toggle_stat(sid)))
    return MenuItem(label="Show stats", enabled=bool(kids), children=tuple(kids))


def menu(listing: dict | None, *, catalog: list[dict], chosen: list[str],
         act: Actions) -> MenuItem:
    """The whole menu, as its root."""
    return MenuItem(children=(
        MenuItem(label=f"Open {APP}", run=act.open_app),
        SEPARATOR,
        MenuItem(label=f"Running: {running(listing)}", enabled=False),
        presets_menu(listing or {}, act),
        stats_menu(catalog, chosen=chosen, act=act),
        SEPARATOR,
        MenuItem(label="Quit the tray icon", run=act.quit),
    ))
