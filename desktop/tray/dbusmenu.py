# SPDX-License-Identifier: MIT
"""
desktop.tray.dbusmenu — a menu exported over D-Bus as com.canonical.dbusmenu,
the menu a StatusNotifierItem points the panel at (sni.py).

The menu is a tree of MenuItem records (models.py), numbered depth-first
from the root's 0 each time it's set. The panel reads the layout, and calls
Event when an entry is clicked and AboutToShow before it opens a menu: the
moment to bring the entries up to date, rather than on a timer. Entries
whose text or state changed, in a tree of the same shape (a figure that
moved), are sent as ItemsPropertiesUpdated, which the panel applies to a
menu as it shows; a tree of another shape as LayoutUpdated, which rebuilds
it.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from gi.repository import Gio, GLib

from desktop.tray.models import MenuItem

log = logging.getLogger("openchassis.tray")

INTERFACE = "com.canonical.dbusmenu"
XML = """
<node>
  <interface name="com.canonical.dbusmenu">
    <property name="Version" type="u" access="read"/>
    <property name="TextDirection" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="IconThemePath" type="as" access="read"/>
    <method name="GetLayout">
      <arg type="i" name="parentId" direction="in"/>
      <arg type="i" name="recursionDepth" direction="in"/>
      <arg type="as" name="propertyNames" direction="in"/>
      <arg type="u" name="revision" direction="out"/>
      <arg type="(ia{sv}av)" name="layout" direction="out"/>
    </method>
    <method name="GetGroupProperties">
      <arg type="ai" name="ids" direction="in"/>
      <arg type="as" name="propertyNames" direction="in"/>
      <arg type="a(ia{sv})" name="properties" direction="out"/>
    </method>
    <method name="GetProperty">
      <arg type="i" name="id" direction="in"/>
      <arg type="s" name="name" direction="in"/>
      <arg type="v" name="value" direction="out"/>
    </method>
    <method name="Event">
      <arg type="i" name="id" direction="in"/>
      <arg type="s" name="eventId" direction="in"/>
      <arg type="v" name="data" direction="in"/>
      <arg type="u" name="timestamp" direction="in"/>
    </method>
    <method name="EventGroup">
      <arg type="a(isvu)" name="events" direction="in"/>
      <arg type="ai" name="idErrors" direction="out"/>
    </method>
    <method name="AboutToShow">
      <arg type="i" name="id" direction="in"/>
      <arg type="b" name="needUpdate" direction="out"/>
    </method>
    <method name="AboutToShowGroup">
      <arg type="ai" name="ids" direction="in"/>
      <arg type="ai" name="updatesNeeded" direction="out"/>
      <arg type="ai" name="idErrors" direction="out"/>
    </method>
    <signal name="ItemsPropertiesUpdated">
      <arg type="a(ia{sv})" name="updatedProps"/>
      <arg type="a(ias)" name="removedProps"/>
    </signal>
    <signal name="LayoutUpdated">
      <arg type="u" name="revision"/>
      <arg type="i" name="parent"/>
    </signal>
    <signal name="ItemActivationRequested">
      <arg type="i" name="id"/>
      <arg type="u" name="timestamp"/>
    </signal>
  </interface>
</node>
"""


def variant(value) -> GLib.Variant:
    """A property's value as the variant dbusmenu expects."""
    if isinstance(value, bool):
        return GLib.Variant("b", value)
    if isinstance(value, int):
        return GLib.Variant("i", value)
    return GLib.Variant("s", str(value))


def number(root: MenuItem, base: int = 1) -> dict[int, tuple[MenuItem, list[int]]]:
    """Each entry by its id, with its children's ids: the root 0, the rest
    depth-first from `base`."""
    out: dict[int, tuple[MenuItem, list[int]]] = {}

    def visit(item: MenuItem) -> int:
        me = base + len(out) - 1 if out else 0
        out[me] = (item, [])
        out[me][1].extend(visit(c) for c in item.children)
        return me
    visit(root)
    return out


def shape(items: dict[int, tuple[MenuItem, list[int]]]) -> dict:
    """What the panel sees of a numbered menu: each entry's properties and
    children, not what a click on it does."""
    return {i: (item.properties(), kids) for i, (item, kids) in items.items()}


STRUCTURAL = ("type", "children-display", "toggle-type")


def frame(seen: dict) -> dict:
    """A shape without what can change in place: each entry's kind and
    children, not its text or state."""
    return {i: ({k: props.get(k) for k in STRUCTURAL}, kids) for i, (props, kids) in seen.items()}


def changes(before: dict, after: dict) -> tuple[list, list]:
    """Between two shapes of one frame: each changed entry's properties,
    and those it no longer has (back to the spec's defaults)."""
    updated, removed = [], []
    for i, (props, _kids) in after.items():
        was = before[i][0]
        if props != was:
            updated.append((i, {k: variant(v) for k, v in props.items()}))
            gone = [k for k in was if k not in props]
            if gone:
                removed.append((i, gone))
    return updated, removed


class DBusMenu:
    """The menu at `path` on `bus`. `about_to_show` is called before a menu
    opens, with the entry's id; it may call set() with a fresh tree."""

    def __init__(self, bus: Gio.DBusConnection, path: str, *,
                 about_to_show: Callable[[int], None] | None = None) -> None:
        self._bus, self._path = bus, path
        self._about_to_show = about_to_show
        self._items = number(MenuItem(children=()))
        self._base = 1                         # the first id of this numbering
        self._revision = 0
        info = Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0]
        self._reg = bus.register_object(path, info, self._call, self._get, None)

    def set(self, root: MenuItem) -> None:
        """Show `root`'s children as the menu, and tell the panel if what it
        shows changed. Only then, and with a rebuild only if its shape did:
        the panel rebuilds the menu each time it's told, and a submenu
        caught mid-rebuild shows greyed.

        A rebuild numbers the entries from ids never used: Plasma makes an
        entry's submenu only when it first sees its id, and keeps an entry
        it has (its kind and submenu as they were) while its id lasts."""
        items, before = number(root, self._base), self._items
        self._items = items                    # the clicks' callbacks, fresh either way
        now, was = shape(items), shape(before)
        if now == was:
            return
        if frame(now) == frame(was):
            self._bus.emit_signal(None, self._path, INTERFACE, "ItemsPropertiesUpdated",
                                  GLib.Variant("(a(ia{sv})a(ias))", changes(was, now)))
            return
        self._base = max(before) + 1
        self._items = number(root, self._base)
        self._revision += 1
        self._bus.emit_signal(None, self._path, INTERFACE, "LayoutUpdated",
                              GLib.Variant("(ui)", (self._revision, 0)))

    def unregister(self) -> None:
        self._bus.unregister_object(self._reg)

    def layout(self, parent: int, depth: int) -> tuple:
        """The (ia{sv}av) layout from `parent`, `depth` levels down (-1: all)."""
        item, kids = self._items[parent]
        props = {k: variant(v) for k, v in item.properties().items()}
        children = [] if depth == 0 else [
            GLib.Variant("(ia{sv}av)", self.layout(k, depth - 1)) for k in kids]
        return (parent, props, children)

    # -- D-Bus -----------------------------------------------------------------

    def _get(self, _bus, _sender, _path, _iface, name: str) -> GLib.Variant | None:
        return {"Version": GLib.Variant("u", 3), "TextDirection": GLib.Variant("s", "ltr"),
                "Status": GLib.Variant("s", "normal"),
                "IconThemePath": GLib.Variant("as", [])}.get(name)

    def _call(self, _bus, _sender, _path, _iface, method: str,
              params: GLib.Variant, inv: Gio.DBusMethodInvocation) -> None:
        args = params.unpack()
        try:
            inv.return_value(self._answer(method, args))
        except Exception as e:                          # noqa: BLE001 — never kill the loop
            log.warning("dbusmenu %s failed: %s", method, e)
            inv.return_dbus_error("org.freedesktop.DBus.Error.Failed", str(e))

    def _answer(self, method: str, args: tuple) -> GLib.Variant | None:
        """What each method returns; an unknown id is passed over."""
        if method == "GetLayout":
            gone = (args[0], {}, [])           # renumbered since: nothing under it
            layout = self.layout(args[0], args[1]) if args[0] in self._items else gone
            return GLib.Variant("(u(ia{sv}av))", (self._revision, layout))
        if method == "GetGroupProperties":
            ids = args[0] or list(self._items)
            return GLib.Variant("(a(ia{sv}))", ([
                (i, {k: variant(v) for k, v in self._items[i][0].properties().items()})
                for i in ids if i in self._items],))
        if method == "GetProperty":
            props = self._items.get(args[0], (MenuItem(), []))[0].properties()
            return GLib.Variant("(v)", (variant(props.get(args[1], "")),))
        if method == "Event":
            self._event(args[0], args[1])
            return None
        if method == "EventGroup":
            for i, event, _data, _t in args[0]:
                self._event(i, event)
            return GLib.Variant("(ai)", ([i for i, *_ in args[0] if i not in self._items],))
        if method == "AboutToShow":
            return GLib.Variant("(b)", (self._show(args[0]),))
        if method == "AboutToShowGroup":
            return GLib.Variant("(aiai)", ([i for i in args[0] if self._show(i)], []))
        raise ValueError(f"no method {method}")

    def _show(self, i: int) -> bool:
        """Before a menu opens: whether its entries changed."""
        before = self._revision
        if self._about_to_show:
            self._about_to_show(i)
        return self._revision != before

    def _event(self, i: int, event: str) -> None:
        item = self._items.get(i, (None, []))[0]
        if event == "clicked" and item is not None and item.run and item.enabled:
            # After the reply: what it does may take a moment, or reshape the menu.
            GLib.idle_add(lambda: item.run() and False)
