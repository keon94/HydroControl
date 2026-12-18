# SPDX-License-Identifier: MIT
"""
desktop.tray.app — the tray icon's process: one per session, on the session bus.

It asks the daemon for the figures it shows at the daemon's own monitoring
interval (/api/stats says how soon to ask again), as the tooltip is read
whenever the pointer rests on the icon and has to be current by then, and
the menu's Show stats shows them as they change, open or not. The
presets are asked for again only when the count of presets put in force
moves, and when the menu is about to open. Requests run off the main loop,
so a daemon slow to answer never holds the panel up.
"""

from __future__ import annotations

import logging
import shutil
import subprocess
import sys
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from desktop.consts_shell import APP_ID, DESKTOP_ID, LAUNCHER  # noqa: E402
from desktop.tray import prefs, view  # noqa: E402
from desktop.tray.client import DaemonClient  # noqa: E402
from desktop.tray.dbusmenu import DBusMenu  # noqa: E402
from desktop.tray.sni import MENU_PATH, StatusNotifierItem  # noqa: E402

log = logging.getLogger("hydroc.tray")

BUS_NAME = APP_ID + ".Tray"                 # one tray per session
ICON, ICON_DIR = "hydrocontrol", str(Path(__file__).resolve().parent.parent / "app" / "icons")
RETRY_MS = 5000                             # the daemon down: how soon to look again
IDLE_MS = 5000                              # no figures shown: the title alone, now and then
NO_ITEMS = "-"                              # names no figure: an empty list would ask for all
DBUS_NAME_EXISTS = 3                        # RequestName: another holds it


class Tray:
    """The icon, its tooltip and its menu, kept up to date."""

    def __init__(self, bus: Gio.DBusConnection, loop: GLib.MainLoop) -> None:
        self._bus, self._loop = bus, loop
        self._client = DaemonClient()
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tray")
        self._prefs = prefs.load()
        self._catalog: list[dict] = []
        self._listing: dict | None = None
        self._rows: list[dict] | None = None
        self._seq: int | None = None
        self._act = view.Actions(open_app=self.open_app, set_preset=self.set_preset,
                                 toggle_stat=self.toggle_stat, quit=loop.quit)
        self._menu = DBusMenu(bus, MENU_PATH, about_to_show=self._about_to_show)
        self._item = StatusNotifierItem(bus, app_id=APP_ID, title=view.APP, icon=ICON,
                                        icon_dir=ICON_DIR, on_activate=self.open_app)
        self._repaint()
        self._refresh()

    # -- what a click does -------------------------------------------------

    def open_app(self) -> None:
        """The app's window: the installed launcher, else this checkout's."""
        app = Gio.DesktopAppInfo.new(DESKTOP_ID)
        try:
            if app is not None and app.launch([], None):
                return
        except GLib.Error as e:
            log.warning("tray: %s didn't start: %s", DESKTOP_ID, e.message)
        cmd = [LAUNCHER] if shutil.which(LAUNCHER) else [sys.executable, "-m", "desktop"]
        subprocess.Popen(cmd, cwd=Path(__file__).resolve().parents[2],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def set_preset(self, pid: str) -> None:
        """Put `pid` in force; the daemon announces it, the tray a refusal,
        or that it had no answer in time (the service may still finish)."""
        def done(reply: dict | None) -> None:
            if reply is None:
                self._tell("Preset not put in force", view.NOT_RUNNING)
            elif reply.get("ok", True) is None:
                self._tell("Preset still being put in force?", reply["error"])
            elif not reply.get("ok", True):
                self._tell("Preset not put in force", reply.get("error") or "refused")
            self._refresh()
        self._run(lambda: self._client.post("/api/preset", {"preset": pid, "via": "tray"}), done)

    def toggle_stat(self, sid: str) -> None:
        self._prefs = prefs.toggled(self._prefs, self._catalog, sid)
        prefs.save(self._prefs)
        self._repaint()
        self._refresh()

    # -- keeping up --------------------------------------------------------

    def _refresh(self) -> bool:
        """Ask for the figures (and the catalogue, until it has come); then
        again, as soon as the daemon says. With none chosen, the empty list
        still says whether the daemon is up and if a preset was put in force."""
        catalog = self._catalog

        def ask() -> tuple:
            got = catalog or (self._client.get("/api/stats/catalog") or {}).get("stats", [])
            items = ",".join(prefs.shown(self._prefs, got)) or NO_ITEMS
            return got, self._client.get("/api/stats?items=" + items)
        self._run(ask, self._took)
        return False

    def _took(self, got: tuple) -> None:
        self._catalog, stats = got
        if not stats or "rows" not in stats:
            self._item.set_active(False)
            self._listing, self._rows, self._seq = None, None, None
            self._repaint()
            GLib.timeout_add(RETRY_MS, self._refresh)
            return
        self._item.set_active(True)
        self._rows = stats["rows"] if prefs.shown(self._prefs, self._catalog) else None
        if self._listing is None or stats["preset_seq"] != self._seq:
            self._run(lambda: self._client.get("/api/presets"), self._listed)
        self._seq = stats["preset_seq"]
        self._repaint()
        GLib.timeout_add(stats["poll_ms"] if self._rows else IDLE_MS, self._refresh)

    def _listed(self, listing: dict | None) -> None:
        if listing is not None:
            self._listing = listing
            self._repaint()

    def _about_to_show(self, _item: int) -> None:
        """The menu opening: the presets as they are, before it shows."""
        listing = self._client.get("/api/presets")
        if listing is not None:
            self._listing = listing
            self._menu.set(self._root())

    def _repaint(self) -> None:
        self._item.set_tooltip(*view.tooltip(self._listing, self._rows))
        self._menu.set(self._root())

    def _root(self):
        return view.menu(self._listing, catalog=self._catalog, rows=self._rows,
                         chosen=prefs.shown(self._prefs, self._catalog), act=self._act)

    # -- helpers -----------------------------------------------------------

    def _run(self, work, then) -> None:
        """`work` off the main loop, `then` with its result back on it."""
        def back(f: Future) -> None:
            GLib.idle_add(lambda: then(f.result()) and False)
        self._pool.submit(work).add_done_callback(back)

    def _tell(self, summary: str, body: str) -> None:
        """A desktop notification, from the tray itself."""
        self._bus.call("org.freedesktop.Notifications", "/org/freedesktop/Notifications",
                       "org.freedesktop.Notifications", "Notify",
                       GLib.Variant("(susssasa{sv}i)", (view.APP, 0, ICON, summary, body,
                                                        [], {}, -1)),
                       None, Gio.DBusCallFlags.NONE, -1, None, None)


def claim(bus: Gio.DBusConnection) -> bool:
    """The session's one tray: False if another holds the name."""
    reply = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus",
                          "org.freedesktop.DBus", "RequestName",
                          GLib.Variant("(su)", (BUS_NAME, 0x4)),       # DO_NOT_QUEUE
                          GLib.VariantType("(u)"), Gio.DBusCallFlags.NONE, -1, None)
    return reply.unpack()[0] != DBUS_NAME_EXISTS


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    except GLib.Error as e:
        log.error("tray: no session bus: %s", e.message)
        return 1
    if not claim(bus):
        log.info("tray: already in the panel")
        return 0
    loop = GLib.MainLoop()
    Tray(bus, loop)
    loop.run()
    return 0
