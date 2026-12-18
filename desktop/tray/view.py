# SPDX-License-Identifier: MIT
"""
desktop.tray.view — what the tray shows, from what the daemon serves: the
tooltip and the figures in the menu from /api/stats's rows, the rest of
the menu from /api/presets and /api/stats/catalog. Plain functions of their inputs; what a click does is
handed in (Actions).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from html import escape

from desktop.tray.models import CHECKMARK, RADIO, SEPARATOR, MenuItem

APP = "HydroControl"
NOT_RUNNING = "the service isn't running"
NONE_CHOSEN = "No figures chosen"
WAITING = "Waiting for the service"
POWER_NAMES = {"ac": "the power brick", "usbc": "USB-C", "battery": "battery"}
DEFAULT = "Default"          # a mode's own settings, under the mode's name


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
    """Set preset ▸ a submenu per mode, its presets in it, the mode's own
    first as Default; a mode the firmware refuses on this power source
    greyed, saying why."""
    modes = []
    for mode in listing.get("native", []):
        mine = sorted((p for p in listing.get("presets", []) if p.get("base") == mode["id"]),
                      key=lambda p: not p.get("builtin"))
        why = refusal(mode, listing.get("power_now"))
        kids = tuple(MenuItem(label=DEFAULT if p.get("builtin") else p["name"], toggle=RADIO,
                              on=p["id"] == listing.get("applied"),
                              run=lambda pid=p["id"]: act.set_preset(pid))
                     for p in mine)
        modes.append(MenuItem(label=f"{mode['name']} — {why}" if why else mode["name"],
                              enabled=not why and bool(kids), children=kids))
    return MenuItem(label="Set preset", enabled=bool(modes), children=tuple(modes))


def sectioned(entries: list[tuple[str, MenuItem]]) -> list[MenuItem]:
    """(section, entry) pairs as entries, a separator between sections."""
    out: list[MenuItem] = []
    group = None
    for g, item in entries:
        if group is not None and g != group:
            out.append(SEPARATOR)
        group = g
        out.append(item)
    return out


def figures(rows: list[dict] | None, *, chosen: list[str]) -> list[MenuItem]:
    """The figures as they read now, one an entry, a section at a time.
    Read only: a click does nothing, but they aren't greyed, to be read."""
    if not chosen:
        return [MenuItem(label=NONE_CHOSEN, enabled=False)]
    if not rows:
        return [MenuItem(label=WAITING, enabled=False)]
    return sectioned([(r["group"], MenuItem(label=f"{r['group']} · {r['label']}: {r['text']}"))
                      for r in rows])


def choose_menu(catalog: list[dict], *, chosen: list[str], act: Actions) -> MenuItem:
    """Choose stats ▸ a checkmark per figure, a section at a time: those
    the tooltip and Show stats show."""
    kids = sectioned([(s["group"], MenuItem(label=f"{s['group']} · {s['label']}",
                                            toggle=CHECKMARK, on=s["id"] in chosen,
                                            run=lambda sid=s["id"]: act.toggle_stat(sid)))
                      for s in catalog])
    return MenuItem(label="Choose stats", enabled=bool(kids), children=tuple(kids))


def stats_menu(catalog: list[dict], *, chosen: list[str], rows: list[dict] | None,
               act: Actions) -> MenuItem:
    """Show stats ▸ the chosen figures, live; then Choose stats."""
    kids = (*figures(rows, chosen=chosen), SEPARATOR,
            choose_menu(catalog, chosen=chosen, act=act))
    return MenuItem(label="Show stats", enabled=bool(catalog), children=kids)


def menu(listing: dict | None, *, catalog: list[dict], chosen: list[str],
         rows: list[dict] | None = None, act: Actions) -> MenuItem:
    """The whole menu, as its root."""
    return MenuItem(children=(
        MenuItem(label=f"Open {APP}", run=act.open_app),
        SEPARATOR,
        MenuItem(label=f"Running: {running(listing)}", enabled=False),
        presets_menu(listing or {}, act),
        stats_menu(catalog, chosen=chosen, rows=rows, act=act),
        SEPARATOR,
        MenuItem(label="Quit the tray icon", run=act.quit),
    ))
