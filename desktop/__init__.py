# SPDX-License-Identifier: MIT
"""The desktop application: a GTK window around the page the daemon serves
(window.py), the panel's tray icon (tray/), the daemon's Python client
(client/), and the shell integrations the installer adds when it finds the
shell (plugins/). Each is a client of hydroc-server; none touches the
hardware itself.
"""
