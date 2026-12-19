# SPDX-License-Identifier: MIT
"""
desktop.tray.sni — the icon in the panel: an org.kde.StatusNotifierItem.

The item is an object on the session bus, under a name of its own, that the
panel finds through the StatusNotifierWatcher it registers with. Its
tooltip's title is plain text, its subtitle may carry markup (the spec
allows it there and nowhere else); the menu is a dbusmenu at MENU_PATH.
When the panel restarts, the watcher comes back and the item registers
again.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable

from gi.repository import Gio, GLib

log = logging.getLogger("openchassis.tray")

INTERFACE = "org.kde.StatusNotifierItem"
PATH, MENU_PATH = "/StatusNotifierItem", "/MenuBar"
WATCHER = "org.kde.StatusNotifierWatcher"
WATCHER_PATH = "/StatusNotifierWatcher"
XML = """
<node>
  <interface name="org.kde.StatusNotifierItem">
    <property name="Category" type="s" access="read"/>
    <property name="Id" type="s" access="read"/>
    <property name="Title" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="WindowId" type="i" access="read"/>
    <property name="IconName" type="s" access="read"/>
    <property name="IconThemePath" type="s" access="read"/>
    <property name="IconPixmap" type="a(iiay)" access="read"/>
    <property name="OverlayIconName" type="s" access="read"/>
    <property name="AttentionIconName" type="s" access="read"/>
    <property name="ToolTip" type="(sa(iiay)ss)" access="read"/>
    <property name="ItemIsMenu" type="b" access="read"/>
    <property name="Menu" type="o" access="read"/>
    <method name="ContextMenu"><arg name="x" type="i" direction="in"/><arg name="y" type="i" direction="in"/></method>
    <method name="Activate"><arg name="x" type="i" direction="in"/><arg name="y" type="i" direction="in"/></method>
    <method name="SecondaryActivate"><arg name="x" type="i" direction="in"/><arg name="y" type="i" direction="in"/></method>
    <method name="Scroll"><arg name="delta" type="i" direction="in"/><arg name="orientation" type="s" direction="in"/></method>
    <signal name="NewTitle"/>
    <signal name="NewIcon"/>
    <signal name="NewToolTip"/>
    <signal name="NewStatus"><arg name="status" type="s"/></signal>
  </interface>
</node>
"""


class StatusNotifierItem:
    """The icon, `icon` named in `icon_dir` (else the theme's), its menu
    opened by any click; `on_activate` for the middle click."""

    def __init__(self, bus: Gio.DBusConnection, *, app_id: str, title: str,
                 icon: str, icon_dir: str = "",
                 on_activate: Callable[[], None] | None = None) -> None:
        self._bus = bus
        self.name = f"org.kde.StatusNotifierItem-{os.getpid()}-1"
        self._props = {"Category": GLib.Variant("s", "Hardware"),
                       "Id": GLib.Variant("s", app_id),
                       "Title": GLib.Variant("s", title),
                       "Status": GLib.Variant("s", "Active"),
                       "WindowId": GLib.Variant("i", 0),
                       "IconName": GLib.Variant("s", icon),
                       "IconThemePath": GLib.Variant("s", icon_dir),
                       "IconPixmap": GLib.Variant("a(iiay)", []),
                       "OverlayIconName": GLib.Variant("s", ""),
                       "AttentionIconName": GLib.Variant("s", ""),
                       "ToolTip": GLib.Variant("(sa(iiay)ss)", ("", [], title, "")),
                       "ItemIsMenu": GLib.Variant("b", True),
                       "Menu": GLib.Variant("o", MENU_PATH)}
        self._on_activate = on_activate
        info = Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0]
        self._reg = bus.register_object(PATH, info, self._call, self._get, None)
        self._owner = Gio.bus_own_name_on_connection(
            bus, self.name, Gio.BusNameOwnerFlags.NONE, None, None)
        self._watch = Gio.bus_watch_name_on_connection(
            bus, WATCHER, Gio.BusNameWatcherFlags.NONE, self._register, None)

    def set_tooltip(self, title: str, body: str) -> None:
        """The tooltip: `title` plain, `body` with markup (<b>, <br/>)."""
        tip = GLib.Variant("(sa(iiay)ss)", ("", [], title, body))
        if tip.equal(self._props["ToolTip"]):
            return
        self._props["ToolTip"] = tip
        self._emit("NewToolTip")

    def set_active(self, active: bool) -> None:
        """Passive, the panel may tuck the icon away: the service is down."""
        status = "Active" if active else "Passive"
        if self._props["Status"].unpack() != status:
            self._props["Status"] = GLib.Variant("s", status)
            self._emit("NewStatus", GLib.Variant("(s)", (status,)))

    def close(self) -> None:
        Gio.bus_unwatch_name(self._watch)
        Gio.bus_unown_name(self._owner)
        self._bus.unregister_object(self._reg)

    def _emit(self, signal: str, params: GLib.Variant | None = None) -> None:
        self._bus.emit_signal(None, PATH, INTERFACE, signal, params)

    def _register(self, bus: Gio.DBusConnection, _name: str, _owner: str) -> None:
        """The watcher is there (again): tell it of the item."""
        bus.call(WATCHER, WATCHER_PATH, WATCHER, "RegisterStatusNotifierItem",
                 GLib.Variant("(s)", (self.name,)), None, Gio.DBusCallFlags.NONE,
                 -1, None, self._registered)

    @staticmethod
    def _registered(bus: Gio.DBusConnection, result: Gio.AsyncResult) -> None:
        try:
            bus.call_finish(result)
        except GLib.Error as e:
            log.warning("tray: the panel's watcher refused the icon: %s", e.message)

    def _get(self, _bus, _sender, _path, _iface, name: str) -> GLib.Variant | None:
        return self._props.get(name)

    def _call(self, _bus, _sender, _path, _iface, method: str,
              _params: GLib.Variant, inv: Gio.DBusMethodInvocation) -> None:
        if method in ("Activate", "SecondaryActivate") and self._on_activate:
            GLib.idle_add(lambda: self._on_activate() and False)
        inv.return_value(None)
