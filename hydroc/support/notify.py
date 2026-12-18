# SPDX-License-Identifier: MIT
"""
hydroc.support.notify — a desktop notification for the user at the keyboard.

The daemon runs as root, and a notification belongs on the session bus of
whoever is using the machine. So it is sent as that user (the active seat's,
hydroc.security.apitoken.seat_uid), to their bus, with `notify-send`. Each one
replaces the last, so pressing the performance button five times leaves one
popup, not five. Transient: it shows and goes, without filling the history.

Best effort and off the caller's thread: no session, no bus, no notify-send
or a slow notification server costs a debug line, never the change that was
being announced.
"""

from __future__ import annotations

import logging
import os
import pwd
import shutil
import subprocess
import threading

from hydroc.security.apitoken import seat_uid

log = logging.getLogger("hydroc.notify")

APP = "HydroControl"
DESKTOP_ENTRY = "hydrocontrol"     # desktop/hydrocontrol.desktop
ICON = "hydrocontrol"          # the launcher's (hydrocontrol.desktop), desktop/icons
TIMEOUT_MS = 3000

ENABLED = True                     # the test suite turns it off (tests/__init__.py)

_lock = threading.Lock()
_last_id: dict[int, int] = {}      # uid -> the notification to replace


def command(summary: str, body: str, uid: int | None, replace: int | None,
            as_root: bool) -> tuple[list[str], dict] | None:
    """The command line and environment that show it to `uid`, or None
    without a session to show it in. Pure but for the bus check."""
    exe = shutil.which("notify-send")
    if exe is None or uid is None:
        return None
    run = f"/run/user/{uid}"
    if not os.path.exists(os.path.join(run, "bus")):
        return None
    argv = [exe, "-a", APP, "-i", ICON, "-e", "-p", "-t", str(TIMEOUT_MS),
            "-h", f"string:desktop-entry:{DESKTOP_ENTRY}"]
    if replace:
        argv += ["-r", str(replace)]
    argv += ["--", summary] + ([body] if body else [])
    env = {"PATH": "/usr/bin:/bin", "XDG_RUNTIME_DIR": run,
           "DBUS_SESSION_BUS_ADDRESS": f"unix:path={run}/bus"}
    if as_root:
        # The session bus only takes its own user. setpriv rather than
        # runuser: no PAM session, so no journal lines per popup.
        try:
            pw = pwd.getpwuid(uid)
        except KeyError:
            return None
        env["HOME"] = pw.pw_dir
        argv = ["setpriv", f"--reuid={uid}", f"--regid={pw.pw_gid}",
                "--init-groups", "--"] + argv
    return argv, env


def _send(summary: str, body: str) -> None:
    root = os.geteuid() == 0
    uid = seat_uid() if root else os.getuid()
    with _lock:
        built = command(summary, body, uid, _last_id.get(uid), root)
        if built is None:
            log.debug("no desktop session to tell: %s", summary)
            return
        argv, env = built
        try:
            r = subprocess.run(argv, env=env, capture_output=True, text=True,
                               timeout=5)
        except (OSError, subprocess.TimeoutExpired) as e:
            log.debug("notification not shown: %s", e)
            return
        if r.returncode != 0:
            log.debug("notification not shown: %s", (r.stderr or "").strip())
            return
        try:
            _last_id[uid] = int(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            pass


def notify(summary: str, body: str = "") -> None:
    """Show it, in the background."""
    if not ENABLED:
        return
    threading.Thread(target=_send, args=(summary, body), daemon=True,
                     name="notify").start()
