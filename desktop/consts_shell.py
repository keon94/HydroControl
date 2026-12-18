# SPDX-License-Identifier: MIT
"""The constants the shells around the UI share: the app window
(desktop/window.py) and the tray icon (desktop/tray/)."""

APP_ID = "com.eluktronics.HydroControl"
DESKTOP_ID = "hydrocontrol.desktop"       # desktop/hydrocontrol.desktop, installed
LAUNCHER = "hydrocontrol"                 # the window's launcher, on PATH once installed
HOST, PORT = "127.0.0.1", 8781
URL = f"http://{HOST}:{PORT}/"
