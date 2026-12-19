# SPDX-License-Identifier: MIT
"""Where the daemons say what they are doing.

One setup for every long-running process, so a failure reads the same in a
terminal and in `journalctl -u openchassis-server`:

  * in a terminal, each line carries the time and the level;
  * under systemd the journal stamps the time itself, so a line carries a
    syslog priority prefix instead ("<3>" for an error). journald strips it
    and files the line at that priority, which is what makes
    `journalctl -p warning` and the red/bold rendering work.

Loggers are named after the part speaking (openchassis.server, openchassis.token, ...),
and the name is on every line: "who said this" is half of every question a
log gets asked.

The server also keeps its last lines in memory (`recent`), for the app's log
pane: what's there when the pane opens, then each new line as it is logged.
"""

from __future__ import annotations

import logging
import os
import queue
import sys
import time
from collections import deque

from engine.support.models import LogLine

# logging level -> syslog priority (sd-daemon(3)).
_PRIORITY = ((logging.CRITICAL, 2), (logging.ERROR, 3), (logging.WARNING, 4),
             (logging.INFO, 6))


def priority(levelno: int) -> int:
    """The syslog priority journald should file a record at."""
    for level, prio in _PRIORITY:
        if levelno >= level:
            return prio
    return 7                                            # debug


class JournalFormatter(logging.Formatter):
    """`<prio>name: message`. Every line of a multi-line record (a
    traceback) gets the prefix, so journald files all of it at the
    record's priority rather than the first line alone."""

    def __init__(self) -> None:
        super().__init__("%(name)s: %(message)s")

    def format(self, record: logging.LogRecord) -> str:
        prefix = f"<{priority(record.levelno)}>"
        return "\n".join(prefix + line
                         for line in super().format(record).splitlines())


TERMINAL_FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"

# This process's run: a line is "<run>-<seq>", since seq restarts with it.
RUN = f"{os.getpid()}.{time.time_ns()}"
RECENT_LINES = 5000                   # kept in memory for the app's log pane
LISTENER_BACKLOG = 2000               # lines a listener may fall behind by


class Recent(logging.Handler):
    """The last RECENT_LINES records, and each new one handed to whoever is
    listening: each listener has a queue of its own, filled as lines are
    logged. A listener that stops reading misses lines once its queue is
    full; it never holds up the logging."""

    def __init__(self, capacity: int = RECENT_LINES) -> None:
        super().__init__()
        self.lines: deque[LogLine] = deque(maxlen=capacity)
        self._seq = 0
        self._listeners: set[queue.Queue] = set()
        self.setFormatter(logging.Formatter("%(message)s"))   # a traceback included

    def emit(self, record: logging.LogRecord) -> None:
        # Called with self.lock held (Handler.handle).
        try:
            msg = self.format(record)
        except Exception:                                 # noqa: BLE001
            self.handleError(record)
            return
        self._seq += 1
        line = LogLine(self._seq, record.created, record.levelname, record.name, msg)
        self.lines.append(line)
        for q in self._listeners:
            try:
                q.put_nowait(line)
            except queue.Full:
                pass

    def subscribe(self, after: int = 0, backlog: int = LISTENER_BACKLOG,
                  listener=None) -> tuple[list[LogLine], queue.Queue]:
        """The lines kept after `after` (a seq), and a queue of every line
        from then on: taken together, so none is missed or seen twice.
        `listener`, anything with a put_nowait() that never blocks and
        raises queue.Full when full, stands in for the queue."""
        q = listener if listener is not None else queue.Queue(backlog)
        with self.lock:
            kept = [line for line in self.lines if line.seq > after]
            self._listeners.add(q)
        return kept, q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self.lock:
            self._listeners.discard(q)


recent = Recent()


def under_journal(stream=None) -> bool:
    """Is `stream` connected to the journal? systemd sets JOURNAL_STREAM to
    the device:inode of the stream it connected, so a terminal the unit's
    process later writes to is not mistaken for it."""
    stream = stream or sys.stderr
    want = os.environ.get("JOURNAL_STREAM", "")
    try:
        st = os.fstat(stream.fileno())
    except (OSError, ValueError, AttributeError):
        return False
    return want == f"{st.st_dev}:{st.st_ino}"


def setup(verbose: bool = False, stream=None) -> logging.Logger:
    """Configure the `openchassis` logger once; return it. `verbose` adds the
    debug lines (every request, client disconnects)."""
    stream = stream or sys.stderr
    root = logging.getLogger("openchassis")
    for h in list(root.handlers):
        root.removeHandler(h)
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JournalFormatter() if under_journal(stream)
                         else logging.Formatter(TERMINAL_FORMAT, "%H:%M:%S"))
    root.addHandler(handler)
    root.addHandler(recent)
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    root.propagate = False
    return root


def log_changes(log: logging.Logger, what: str, changes) -> None:
    """One line per setting an apply touched: what it was, what it is now,
    and the error if it didn't take. Nothing to change is said too, so a
    silent log never means "did it even run?"."""
    if not changes:
        log.info("%s: nothing to change", what)
    for c in changes:
        if c.ok:
            log.info("%s: %s", what, c)
        else:
            log.warning("%s: %s", what, c)
