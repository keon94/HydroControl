# SPDX-License-Identifier: MIT
"""Where the daemons say what they are doing.

One setup for every long-running process, so a failure reads the same in a
terminal and in `journalctl -u hydroc-server`:

  * in a terminal, each line carries the time and the level;
  * under systemd the journal stamps the time itself, so a line carries a
    syslog priority prefix instead ("<3>" for an error). journald strips it
    and files the line at that priority, which is what makes
    `journalctl -p warning` and the red/bold rendering work.

Loggers are named after the part speaking (hydroc.server, hydroc.token, ...),
and the name is on every line: "who said this" is half of every question a
log gets asked.
"""

from __future__ import annotations

import logging
import os
import sys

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
    """Configure the `hydroc` logger once; return it. `verbose` adds the
    debug lines (every request, client disconnects)."""
    stream = stream or sys.stderr
    root = logging.getLogger("hydroc")
    for h in list(root.handlers):
        root.removeHandler(h)
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JournalFormatter() if under_journal(stream)
                         else logging.Formatter(TERMINAL_FORMAT, "%H:%M:%S"))
    root.addHandler(handler)
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    root.propagate = False
    return root
