# SPDX-License-Identifier: MIT
"""The application: one window, and the tray icon put in the panel beside it."""

from __future__ import annotations

import subprocess
import sys

from gi.repository import Gtk

from desktop.consts_shell import APP_ID
from desktop.window.gpu import apply_webkit_env
from desktop.window.privilege import CHECKOUT
from desktop.window.window import Window
from vendors.compat import override


def start_tray() -> None:
    """Put the tray icon (desktop/tray) in the panel if it isn't there. Best
    effort, as its own session: it stays when the window closes, and one
    already in the panel keeps its place (the second only exits)."""
    try:
        subprocess.Popen([sys.executable, "-m", "desktop.tray"], cwd=CHECKOUT,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    except OSError:
        pass


class App(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(application_id=APP_ID)

    @override
    def do_activate(self) -> None:
        start_tray()
        win = self.props.active_window or Window(self)
        win.present()


def main() -> int:
    # Before the first web view: WebKit reads it when it starts its web process.
    apply_webkit_env()
    return App().run(sys.argv)
