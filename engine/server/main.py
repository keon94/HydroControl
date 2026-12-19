# SPDX-License-Identifier: MIT
"""
engine.server.main — starting the daemon, and stopping it.

The port is taken before anything else starts: a second copy that can't
listen must not also rewrite the app's token or grab the profile button.
Then the services, the app's token first so the window can answer the
firmware gate, the rest once the gate opens; then uvicorn, until SIGTERM
(systemctl stop) or Ctrl-C; then the services stop.
"""

from __future__ import annotations

import errno
import logging
import os
import signal
import socket
import subprocess
import sys
import threading

import uvicorn

from engine.core import machine, version
from engine.server.app import create_app
from engine.server.consts_server import HOST, PORT
from engine.server.daemon import Daemon
from engine.support import logs
from vendors.compat import override

log = logging.getLogger("openchassis.server")

# How long open streams (the log) may hold up a stop.
GRACE_S = 2


def unit_active(name: str = "openchassis-server") -> bool | None:
    """Is the systemd unit running? None when systemctl can't say."""
    try:
        r = subprocess.run(("systemctl", "is-active", "--quiet", name), timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.returncode == 0


def why_bind_failed(e: OSError, host: str, port: int) -> str:
    """What to tell someone whose daemon couldn't take its port: who has it
    and what to do instead, not an errno."""
    if e.errno == errno.EADDRINUSE:
        if unit_active():
            return (f"{host}:{port} is taken: openchassis-server.service is already "
                    "running, and it is the daemon the app talks to. Don't "
                    "start a second copy -- restart that one with `sudo "
                    "systemctl restart openchassis-server` and follow it with "
                    "`journalctl -u openchassis-server -f`.")
        return (f"{host}:{port} is taken by another process (`sudo ss -ltnp "
                f"'sport = :{port}'` names it). A copy of this daemon "
                "started by hand is the usual one.")
    if e.errno == errno.EACCES:
        return f"not allowed to bind {host}:{port}: {e.strerror}"
    return f"can't listen on {host}:{port}: {e.strerror or e}"


def banner(daemon: Daemon) -> None:
    """Who is starting: the build, the privileges, the machine and what it
    can do, and the files that steer it. The first thing to read in a
    report, and every line of it was once a question asked after the fact."""
    log.info("OpenChassis daemon %s, pid %d, Python %s",
             version.build_id(), os.getpid(), sys.version.split()[0])
    if os.geteuid() != 0:
        log.warning("not root: EC values and every write are unavailable")
    try:
        m = machine.summary()
    except Exception:                                       # noqa: BLE001
        log.exception("machine identification failed")
        return
    _log_machine(m)
    try:
        _, path = daemon.load()
        log.info("profile: %s", path)
    except SystemExit as e:
        log.error("profile unreadable: %s -- changes will fail until it's "
                  "fixed or removed", e.code)


def _log_machine(m: dict) -> None:
    if not m["identified"]:
        log.warning("machine not identified, so read-only: %s", m["why"])
    else:
        log.info("machine: %s (%s), %s", m["name"], m["key"], m["why"])
    if m.get("error"):
        log.warning("machine: %s", m["error"])
    fw = m.get("firmware") or {}
    if fw.get("status"):
        log.info("firmware: EC %s, BIOS %s -- %s%s", fw.get("ec"), fw.get("bios"),
                 fw["status"], f" ({fw['note']})" if fw.get("note") else "")
    for cap, src in m["capabilities"].items():
        log.info("can: %s (%s)", cap, src)
    for cap, why in m["unavailable"].items():
        log.debug("can't: %s -- %s", cap, why)


def thread_died(args) -> None:
    """A background thread that ends on an exception says so: the default
    hook prints to stderr unformatted, and drops SystemExit altogether."""
    log.error("thread %s died: %s: %s",
              args.thread.name if args.thread else "?",
              args.exc_type.__name__, args.exc_value,
              exc_info=(args.exc_type, args.exc_value, args.exc_traceback))


def bind(host: str, port: int) -> socket.socket:
    """The listening socket. Raises OSError if the port can't be had."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((host, port))
        sock.listen(128)
    except OSError:
        sock.close()
        raise
    sock.set_inheritable(True)
    return sock


def _terminate(signum, _frame) -> None:
    raise SystemExit(f"signal {signal.Signals(signum).name}")


class DaemonServer(uvicorn.Server):
    """uvicorn, ending the daemon's event streams when it stops: it waits
    for every reply to finish first, and a stream's never would."""

    def __init__(self, config: uvicorn.Config, daemon: Daemon) -> None:
        super().__init__(config)
        self._daemon = daemon

    @override
    async def shutdown(self, sockets: list[socket.socket] | None = None) -> None:
        self._daemon.broadcast.close()
        await super().shutdown(sockets)


def serve(daemon: Daemon, sock: socket.socket) -> None:
    """The daemon's services and its HTTP server, until it's told to stop.

    uvicorn stops on SIGTERM and then raises it again, once its own handler
    is gone; ours turns that into SystemExit, so the services stop here
    rather than the process ending under them."""
    signal.signal(signal.SIGTERM, _terminate)
    daemon.add_services()
    daemon.services.start(names={"tokens"})
    daemon.gate.start(daemon.services.start)
    config = uvicorn.Config(create_app(daemon), log_config=None, access_log=False,
                            timeout_graceful_shutdown=GRACE_S)
    log.info("listening on http://%s:%d (loopback only)", *sock.getsockname()[:2])
    try:
        DaemonServer(config, daemon).run(sockets=[sock])
    except KeyboardInterrupt:
        log.info("stopped (Ctrl-C)")
    except SystemExit as e:
        log.info("stopped (%s)", e.code)
    finally:
        sock.close()
        daemon.services.stop()


def _log_uvicorn(root: logging.Logger) -> None:
    """uvicorn's own lines (a malformed request, a slow stop) where the
    daemon's go, formatted alike; its routine ones only with --verbose."""
    uv = logging.getLogger("uvicorn")
    uv.handlers = list(root.handlers)
    uv.setLevel(logging.INFO if root.level <= logging.DEBUG else logging.WARNING)
    uv.propagate = False


def main() -> int:
    _log_uvicorn(logs.setup(verbose="--verbose" in sys.argv))
    threading.excepthook = thread_died
    daemon = Daemon()
    if not os.path.isdir(daemon.ui_dir):
        log.error("UI not found at %s", daemon.ui_dir)
        return 1
    banner(daemon)
    try:
        sock = bind(HOST, PORT)
    except OSError as e:
        log.error("%s", why_bind_failed(e, HOST, PORT))
        return 1
    serve(daemon, sock)
    return 0
