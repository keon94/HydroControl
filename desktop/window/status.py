# SPDX-License-Identifier: MIT
"""The page shown instead of the app while the daemon is not up."""

from __future__ import annotations

from collections.abc import Callable

from gi.repository import GLib, Gtk

from desktop.window.models import LaunchState

MARGIN = 44


def _label(css: str | None = None, width: int = 64) -> Gtk.Label:
    label = Gtk.Label(justify=Gtk.Justification.CENTER, wrap=True, max_width_chars=width)
    if css:
        label.add_css_class(css)
    return label


class StatusPage:
    """A title, what is wrong, a note, and two buttons: the main one (start,
    repair, try again) and Close."""

    def __init__(self, *, on_primary: Callable[[], None], on_close: Callable[[], None]) -> None:
        self._title = _label()
        self._detail = _label("dim-label")
        self._extra = _label("dim-label", width=72)
        self._primary = Gtk.Button(label="Start HydroControl")
        self._primary.add_css_class("suggested-action")
        self._primary.connect("clicked", lambda _b: on_primary())
        self._close = Gtk.Button(label="Close")
        self._close.connect("clicked", lambda _b: on_close())
        self.widget = self._lay_out()
        self.set_title("HydroControl is not running")

    def _lay_out(self) -> Gtk.Box:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=13,
                      valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER,
                      margin_top=MARGIN, margin_bottom=MARGIN,
                      margin_start=MARGIN, margin_end=MARGIN)
        buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10,
                          halign=Gtk.Align.CENTER)
        buttons.append(self._primary)
        buttons.append(self._close)
        for child in (self._title, self._detail, self._extra, buttons):
            box.append(child)
        self._extra.set_visible(False)
        return box

    def show(self, state: LaunchState) -> None:
        """Say what launch_state decided."""
        self.set_title(state.title)
        self._detail.set_text(state.detail)
        self._close.set_label(state.close)
        self._close.set_sensitive(True)
        self._primary.set_visible(bool(state.primary))
        self._primary.set_label(state.primary or "")
        self._primary.set_sensitive(True)
        self._extra.set_text(state.extra or "")
        self._extra.set_visible(bool(state.extra))

    def set_title(self, title: str) -> None:
        self._title.set_markup("<span size='x-large' weight='bold'>"
                               f"{GLib.markup_escape_text(title)}</span>")

    def busy(self, doing: str, *, closable: bool = True) -> None:
        """Working on it: the main button says what, and waits."""
        self._primary.set_label(doing)
        self._primary.set_sensitive(False)
        self._close.set_sensitive(closable)

    def failed(self, detail: str) -> None:
        """It didn't work: say why, and offer to try again."""
        self._detail.set_text(detail)
        self._primary.set_label("Try again")
        self._primary.set_sensitive(True)
        self._close.set_sensitive(True)

    def add_detail(self, more: str) -> None:
        """Append what was found out since (the journal's reason)."""
        if more:
            self._detail.set_text(f"{self._detail.get_text()}\n\n{more}")
