# SPDX-License-Identifier: MIT
"""The constants the shells around the UI share: the app window
(desktop/window/) and the tray icon (desktop/tray/)."""

APP_ID = "io.github.keon94.OpenChassis"
DESKTOP_ID = "openchassis.desktop"       # desktop/openchassis.desktop, installed
LAUNCHER = "openchassis"                 # the window's launcher, on PATH once installed
HOST, PORT = "127.0.0.1", 8781
URL = f"http://{HOST}:{PORT}/"
