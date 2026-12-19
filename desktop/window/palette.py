# SPDX-License-Identifier: MIT
"""The matugen colour sheet, injected into the page and kept current.

Optional: absent, the built-in Nocturne tokens stand and nothing degrades.
"""

from __future__ import annotations

import os

from gi.repository import Gio, GLib, WebKit


def palette_path() -> str:
    """Where matugen writes the generated token sheet.

    Resolving this from $HOME is correct here and nowhere else in the project:
    the window runs as the user. The daemon must never read this path -- it
    runs as root under systemd, where HOME=/root (DESIGN.md §4.4) -- which is
    why the palette is the window's and not something served over /api.
    """
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "openchassis", "palette.css")


class Palette:
    """The token sheet in one content manager: injected, replaced when matugen
    rewrites it (a wallpaper change), dropped when it goes."""

    def __init__(self, content: WebKit.UserContentManager) -> None:
        self._content = content
        self._sheet: WebKit.UserStyleSheet | None = None
        self._monitor: Gio.FileMonitor | None = None

    @property
    def sheet(self) -> WebKit.UserStyleSheet | None:
        return self._sheet

    def load(self) -> None:
        """(Re-)inject the sheet, if there is one."""
        try:
            with open(palette_path(), encoding="utf-8") as fh:
                css = fh.read().strip()
        except OSError:
            css = ""
        if self._sheet is not None:
            self._content.remove_style_sheet(self._sheet)
            self._sheet = None
        if not css:
            return
        # USER origin, and the generated file carries !important: importance,
        # not injection order, is what makes it win over the page's own sheet.
        self._sheet = WebKit.UserStyleSheet(
            css, WebKit.UserContentInjectedFrames.ALL_FRAMES,
            WebKit.UserStyleLevel.USER, None, None)
        self._content.add_style_sheet(self._sheet)

    def watch(self) -> None:
        """Load again whenever the file changes. Watching a path that does not
        exist yet is fine: Gio reports it CREATED if matugen comes later."""
        try:
            self._monitor = Gio.File.new_for_path(palette_path()).monitor_file(
                Gio.FileMonitorFlags.NONE, None)
        except GLib.Error:
            return                                   # a nicety, not a need
        self._monitor.connect("changed", self._changed)

    def _changed(self, _monitor: Gio.FileMonitor, _file: Gio.File,
                 _other: Gio.File | None, event: Gio.FileMonitorEvent) -> None:
        if event in (Gio.FileMonitorEvent.CHANGES_DONE_HINT,
                     Gio.FileMonitorEvent.CREATED, Gio.FileMonitorEvent.DELETED):
            self.load()
