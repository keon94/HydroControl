# SPDX-License-Identifier: MIT
"""
desktop.window — the standalone application window.

The EC needs root and a browser tab does not get root, so there is a privileged
daemon whichever way this is presented. What this adds is a window you launch
from the application menu instead of a URL you have to remember.

It loads the page from the running daemon unchanged: the HTML is the contract
between shell and app, so this window can be replaced by another shell without
touching the UI. When the daemon is not running it shows a status page instead
of a WebKit error, and offers to start (or repair) it through pkexec, so the
password prompt is a desktop dialog rather than a terminal.

    gpu.py        the environment WebKit and GTK need on this machine's GPUs
    launch.py     what stands between the user and a working window
    privilege.py  what pkexec may run, and running it without blocking
    service.py    the daemon's systemd unit and journal
    palette.py    the matugen colour sheet, kept injected
    status.py     the "not running" page
    view.py       the web view, set up for one local page
    window.py     the window: the page, or the status page
    app.py        the application, and main()

    hydrocontrol                     # installed launcher
    python3 -m desktop               # from a checkout
"""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("WebKit", "6.0")
