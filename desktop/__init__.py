# SPDX-License-Identifier: MIT
"""The desktop application: a GTK window around the page the daemon serves
(window/), the panel's tray icon (tray/), the daemon's Python client
(client/), and the shell integrations the installer adds when it finds the
shell (plugins/). Each is a client of openchassis-server; none touches the
hardware itself.
"""
