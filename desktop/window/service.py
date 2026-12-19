# SPDX-License-Identifier: MIT
"""The daemon's systemd unit and its journal, asked without blocking.

The unit's state comes from systemd on the system bus, which is what
`systemctl status` asks too; that finds the unit wherever the distribution
keeps units. The journal has no bus interface, so its tail is journalctl's.
"""

from __future__ import annotations

from collections.abc import Callable

from gi.repository import Gio, GLib

from desktop.window.models import UnitState

SERVICE = "openchassis-server.service"
SYSTEMD = "org.freedesktop.systemd1"
MANAGER_PATH = "/org/freedesktop/systemd1"
RUNNING = frozenset({"active", "activating", "reloading"})
JOURNAL_LINES = 8
UNKNOWN = UnitState(installed=False, active=False)


class UnitLookup:
    """One question to systemd: is the daemon's unit there, and running?"""

    def __init__(self, on_done: Callable[[UnitState], None]) -> None:
        self._on_done = on_done
        self._bus: Gio.DBusConnection | None = None

    def start(self) -> None:
        Gio.bus_get(Gio.BusType.SYSTEM, None, self._got_bus)

    def _got_bus(self, _source: object, result: Gio.AsyncResult) -> None:
        try:
            self._bus = Gio.bus_get_finish(result)
        except GLib.Error:
            self._on_done(UNKNOWN)
            return
        self._bus.call(SYSTEMD, MANAGER_PATH, f"{SYSTEMD}.Manager", "LoadUnit",
                       GLib.Variant("(s)", (SERVICE,)), GLib.VariantType("(o)"),
                       Gio.DBusCallFlags.NONE, -1, None, self._loaded)

    def _loaded(self, bus: Gio.DBusConnection, result: Gio.AsyncResult) -> None:
        try:
            (path,) = bus.call_finish(result).unpack()
        except GLib.Error:
            self._on_done(UNKNOWN)
            return
        bus.call(SYSTEMD, path, "org.freedesktop.DBus.Properties", "GetAll",
                 GLib.Variant("(s)", (f"{SYSTEMD}.Unit",)), GLib.VariantType("(a{sv})"),
                 Gio.DBusCallFlags.NONE, -1, None, self._described)

    def _described(self, bus: Gio.DBusConnection, result: Gio.AsyncResult) -> None:
        try:
            (props,) = bus.call_finish(result).unpack()
        except GLib.Error:
            self._on_done(UNKNOWN)
            return
        self._on_done(UnitState(installed=props.get("LoadState") != "not-found",
                                active=props.get("ActiveState") in RUNNING))


def look_up_unit(on_done: Callable[[UnitState], None]) -> None:
    """Tell on_done what systemd says of the daemon's unit."""
    UnitLookup(on_done).start()


def explain_failure(on_done: Callable[[str], None]) -> None:
    """Why the daemon is not up, from its journal: told "" when there is no
    unit, it is running, or the journal cannot be read."""
    def looked(unit: UnitState) -> None:
        if not unit.installed or unit.active:
            on_done("")
            return
        _tail_journal(on_done)
    look_up_unit(looked)


def _tail_journal(on_done: Callable[[str], None]) -> None:
    try:
        proc = Gio.Subprocess.new(
            ["journalctl", "-u", SERVICE, "-n", "12", "--no-pager", "-o", "cat"],
            Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
    except GLib.Error:
        on_done("")
        return

    def read(p: Gio.Subprocess, result: Gio.AsyncResult) -> None:
        try:
            _ok, out, _err = p.communicate_utf8_finish(result)
        except GLib.Error:
            out = ""
        lines = [line for line in (out or "").splitlines() if line.strip()]
        on_done("\n".join(lines[-JOURNAL_LINES:]))
    proc.communicate_utf8_async(None, None, read)
