# SPDX-License-Identifier: MIT
"""
engine.core.events — what has changed, told to whoever asked.

Every package with something to react to has an events.py holding a Watch:
a piece of state (on mains or battery, the cooling dock there or not) with
how to read it and which kernel subsystems' messages can mean it changed.
Subscribers are told of a change; nobody polls.

    hub = Hub()
    hub.add(battery_events.power_source)
    battery_events.power_source.subscribe(lambda t: print(t.was, "->", t.now))
    hub.start()

How a change is found, and why this way:

  * The kernel announces every device added, removed or changed on a
    netlink socket (NETLINK_KOBJECT_UEVENT, multicast group 1). That is the
    kernel's interface, the same on every distribution, with or without
    udev; udev's own rebroadcast (group 2) adds what its rules add, which
    varies, and nothing here needs it.
  * A message is a trigger, never the answer. It says something in a
    subsystem changed; the Watch then reads the state the documented way
    (sysfs, BlueZ) and tells its subscribers only if it differs. Device
    names (AC0, ADP1, hci0:512) differ between machines and drivers, and
    nothing here depends on them.
  * A plug-in arrives as a burst (the adapter, then the battery, then the
    USB-C port), so a Watch reads `settle` seconds after the last message
    of a burst, and again at each later delay given: the second read is
    for state that lands a little after the kernel's message (BlueZ marks a
    device connected just after the link appears).
  * Waking from sleep is no device's message: it comes from logind's
    PrepareForSleep(false) signal, through `gdbus monitor`, an ordinary
    D-Bus subscription that needs no privilege. On waking every Watch is
    read again, since anything may have changed while asleep.
  * Each read says why it was made, and a change carries it on
    (Transition.cause): the uevents of the burst ("kernel: change ADP1,
    change BAT0"), "on waking", "at start". A change is logged with it;
    each uevent a Watch wants, and a read that found no change, at debug
    (--verbose): a battery sends one every few percent.

One asyncio loop on one thread waits on all of it. Reads and subscribers
run in order on one worker thread, never on the loop, so a slow
subscriber (a preset that writes the EC) delays the next notice rather
than the loop, and two subscribers never run at once.
"""

from __future__ import annotations

import asyncio
import atexit
import logging
import os
import shutil
import socket
import threading
import time
from abc import ABC, abstractmethod
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Generic, TypeVar

from engine.core.models import Transition, Uevent

log = logging.getLogger("openchassis.events")

NETLINK_KOBJECT_UEVENT = 15     # linux/netlink.h; Python's socket module lacks it
KERNEL_GROUP = 1                # the kernel's own messages (udev's are group 2)
RECV_BYTES = 1 << 16

LOGIND = ("gdbus", "monitor", "--system", "--dest", "org.freedesktop.login1",
          "--object-path", "/org/freedesktop/login1")
RESUMED = "PrepareForSleep (false"
SLEEPING = "PrepareForSleep (true"
MONITOR_RETRY_S = (5, 30, 300)  # a dead monitor is restarted after these, then the last

T = TypeVar("T")


def parse(data: bytes) -> Uevent | None:
    """A kernel uevent: "action@devpath", then KEY=value, NUL-separated.
    None for anything else (udev's own messages start "libudev")."""
    parts = data.split(b"\0")
    head = parts[0].decode("utf-8", "replace")
    if "@" not in head or head.startswith("libudev"):
        return None
    props = {}
    for p in parts[1:]:
        k, sep, v = p.decode("utf-8", "replace").partition("=")
        if sep:
            props[k] = v
    action, _, devpath = head.partition("@")
    return Uevent(props.get("ACTION", action), props.get("DEVPATH", devpath),
                  props.get("SUBSYSTEM", ""), props)


def uevent_socket() -> socket.socket:
    s = socket.socket(socket.AF_NETLINK, socket.SOCK_RAW, NETLINK_KOBJECT_UEVENT)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 20)   # bursts at boot
    s.bind((0, KERNEL_GROUP))
    s.setblocking(False)
    return s


class Watch(ABC, Generic[T]):
    """One piece of state and what can change it. A package's events.py
    subclasses this; the hub does the waiting.

    The first read sets the state and tells no one: a subscriber wanting
    the state at start reads `state`. After that, each read that differs
    is a Transition, given to every subscriber in the order they came."""

    name: str = ""
    subsystems: tuple[str, ...] = ()    # whose uevents may mean a change
    settle: tuple[float, ...] = (0.5,)  # read this long after a burst, and again

    def __init__(self) -> None:
        self.state: T | None = None
        self.since: float | None = None     # when it became what it is
        self.error: str | None = None
        self.changes = 0
        self._read = False
        self._subs: list[Callable[[Transition], None]] = []
        self._lock = threading.Lock()

    @abstractmethod
    def read(self) -> T:
        """The state now, from the system. May raise: logged, and the
        state is left as it was."""

    def wants(self, ev: Uevent) -> bool:
        return ev.subsystem in self.subsystems

    def subscribe(self, fn: Callable[[Transition], None]) -> None:
        self._subs.append(fn)

    def check(self, cause: str = "") -> Transition | None:
        """Read now, and tell the subscribers if it changed. `cause`: why
        it was read, for the log and the subscribers."""
        why = f" ({cause})" if cause else ""
        try:
            now = self.read()
        except Exception as e:                          # noqa: BLE001
            if str(e) != self.error:
                log.warning("%s: can't read: %s", self.name, e)
            self.error = str(e)
            return None
        self.error = None
        with self._lock:
            first, was = not self._read, self.state
            self._read = True
            if not first and now == was:
                log.debug("%s: still %s%s", self.name, now, why)
                return None
            self.state, self.since = now, time.time()
            if first:
                log.info("%s: %s%s", self.name, now, why)
                return None
            self.changes += 1
        t = Transition(self.name, was, now, cause)
        log.info("%s: %s -> %s%s", self.name, was, now, why)
        for fn in list(self._subs):
            try:
                fn(t)
            except Exception:                           # noqa: BLE001
                log.exception("%s: a subscriber failed", self.name)
        return t

    def status(self) -> dict:
        return {"state": self.state, "since": self.since, "changes": self.changes,
                "error": self.error}


class Hub:
    """The one place this process waits for the kernel and logind."""

    def __init__(self) -> None:
        self.watches: list[Watch] = []
        self.error: str | None = None
        self.uevents = 0
        self.resumes = 0
        self._raw: list[tuple[tuple[str, ...], Callable[[Uevent], None]]] = []
        self._woke: list[Callable[[], None]] = []
        self._started: list[Callable[[], None]] = []
        self._timers: dict[int, list[asyncio.TimerHandle]] = {}
        self._burst: dict[int, list[str]] = {}     # a Watch's uevents since its last read
        self._loop: asyncio.AbstractEventLoop | None = None
        self._proc: asyncio.subprocess.Process | None = None
        self._thread: threading.Thread | None = None
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="events-worker")

    # -- what to watch -----------------------------------------------------

    def add(self, *watches: Watch) -> None:
        self.watches.extend(watches)

    def on_uevent(self, subsystems: tuple[str, ...],
                  fn: Callable[[Uevent], None]) -> None:
        """Every uevent of these subsystems, as it comes, on the worker."""
        self._raw.append((tuple(subsystems), fn))

    def on_start(self, fn: Callable[[], None]) -> None:
        """Called once, after every Watch's first read: for what acts on
        the state at start."""
        self._started.append(fn)

    def on_resume(self, fn: Callable[[], None]) -> None:
        """Called on waking from sleep, after every Watch is read again."""
        self._woke.append(fn)

    # -- running -----------------------------------------------------------

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        atexit.register(self._stop_monitor)
        self._thread = threading.Thread(target=self._run, name="events", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        try:
            asyncio.run(self._main())
        except Exception as e:                          # noqa: BLE001
            self.error = str(e)
            log.exception("events: stopped: %s", e)

    async def _main(self) -> None:
        self._loop = asyncio.get_running_loop()
        for w in self.watches:                          # the state at start
            await self._loop.run_in_executor(self._worker, w.check, "at start")
        for fn in self._started:
            self._submit(fn)
        try:
            sock = uevent_socket()
        except OSError as e:
            self.error = f"no kernel uevents: {e}"
            log.error("events: %s; nothing will be noticed until restart", self.error)
        else:
            self._loop.add_reader(sock.fileno(), self._readable, sock)
        await self._logind()

    def _readable(self, sock: socket.socket) -> None:
        while True:
            try:
                data = sock.recv(RECV_BYTES)
            except BlockingIOError:
                return
            except OSError as e:          # ENOBUFS: a burst outran us; re-read all
                log.warning("events: %s; reading everything again", e)
                for w in self.watches:
                    self._schedule(w, "missed uevents")
                return
            ev = parse(data)
            if ev is not None:
                self.dispatch(ev)

    def dispatch(self, ev: Uevent) -> None:
        """One uevent, to the watches and raw subscribers wanting it."""
        self.uevents += 1
        for w in self.watches:
            if w.wants(ev):
                what = f"{ev.action} {os.path.basename(ev.devpath)}"
                log.debug("uevent: %s (%s), for %s", what, ev.subsystem, w.name)
                self._schedule(w, what)
        for subs, fn in self._raw:
            if ev.subsystem in subs:
                self._submit(fn, ev)

    def _schedule(self, w: Watch, what: str) -> None:
        """Read `w` after the burst settles: each new message restarts the
        wait. `what` joins the burst's causes, given to each of its reads."""
        loop = self._loop
        if loop is None:
            return
        burst = self._burst.setdefault(id(w), [])
        if what not in burst:
            burst.append(what)
        for h in self._timers.pop(id(w), []):
            h.cancel()
        last = len(w.settle) - 1
        self._timers[id(w)] = [loop.call_later(d, self._read_burst, w, i == last)
                               for i, d in enumerate(w.settle)]

    def _read_burst(self, w: Watch, last: bool) -> None:
        """On the loop: `w` read on the worker, with what its burst was;
        after its last read, the next uevent starts a new burst."""
        burst = self._burst.get(id(w), [])
        cause = "kernel: " + ", ".join(burst) if burst else ""
        if last:
            self._burst.pop(id(w), None)
        self._submit(w.check, cause)

    def call(self, fn: Callable, *args) -> None:
        """`fn` on the worker, in turn with the subscribers."""
        self._submit(fn, *args)

    def _submit(self, fn: Callable, *args) -> None:
        fut = self._worker.submit(fn, *args)
        fut.add_done_callback(_log_failure)

    def resumed(self) -> None:
        """Woken from sleep: everything read again, then the subscribers."""
        self.resumes += 1
        log.info("events: woke from sleep")
        for w in self.watches:
            self._submit(w.check, "on waking")
        for fn in self._woke:
            self._submit(fn)

    async def _logind(self) -> None:
        if shutil.which(LOGIND[0]) is None:
            log.warning("events: %s not found; waking from sleep goes unnoticed",
                        LOGIND[0])
            return
        tries = 0
        while True:
            started = time.monotonic()
            try:
                proc = await asyncio.create_subprocess_exec(
                    *LOGIND, stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.DEVNULL,
                    env={**os.environ, "LC_ALL": "C"})
                assert proc.stdout is not None
                self._proc = proc
                async for line in proc.stdout:
                    text = line.decode("utf-8", "replace")
                    if RESUMED in text:
                        self.resumed()
                    elif SLEEPING in text:
                        log.info("events: going to sleep")
                rc = await proc.wait()
                why = f"exited {rc}"
            except OSError as e:
                why = str(e)
            if time.monotonic() - started > 60:
                tries = 0                     # it ran a while: start the backoff over
            wait = MONITOR_RETRY_S[min(tries, len(MONITOR_RETRY_S) - 1)]
            tries += 1
            log.warning("events: the logind monitor %s; again in %d s", why, wait)
            await asyncio.sleep(wait)

    def _stop_monitor(self) -> None:
        """The monitor ends with us: outside systemd nothing else would
        end it, and it would wait on the bus for good."""
        proc = self._proc
        if proc is not None and proc.returncode is None:
            try:
                proc.terminate()
            except ProcessLookupError:
                pass

    def status(self) -> dict:
        return {"running": self.running, "error": self.error,
                "uevents": self.uevents, "resumes": self.resumes,
                "watches": {w.name: w.status() for w in self.watches}}


def _log_failure(fut) -> None:
    e = fut.exception()
    if e is not None:
        log.error("events: %s", e, exc_info=e)


hub = Hub()          # the process's own; the server adds its watches and starts it
