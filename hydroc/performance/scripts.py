# SPDX-License-Identifier: MIT
"""
hydroc.performance.scripts — the user's own shell scripts, for the CPU and
the GPU.

A preset may carry a script for the CPU and one for the GPU: what the app
has no control for (another tool's settings, e.g. `lact`), run by the
daemon, as root, every time the settings holding them are applied: a
preset put in force, at boot and on waking. They run after the mode
(which may reset what they set) and before the app's own overrides, so
those have the last word.

A script is a setting like the others: its text under its key, and a
switch that's True while it's off ("cpu_script_system", the system's: no
script). Nothing reads a script's effect back, so it is never drift.
"""

from __future__ import annotations

import hashlib
import logging
import subprocess

from hydroc.core.models import Change

log = logging.getLogger(__name__)

# Each script's key, with the switch that turns it off, in the order run.
SCRIPTS = {"cpu_script": "cpu_script_system", "gpu_script": "gpu_script_system"}
MAX_CHARS = 8000
TIMEOUT_S = 60
SHELL = "/bin/sh"
OUTPUT_LINES = 20           # of what a script prints, logged


class ScriptError(ValueError):
    """A script that can't be saved. Says why, for the person saving it."""


def check(raw) -> str | None:
    """`raw` as a script, or None for none (blank is none)."""
    if raw is None:
        return None
    if not isinstance(raw, str):
        raise ScriptError("a script is text")
    if "\0" in raw:
        raise ScriptError("a script can't hold a NUL character")
    if len(raw) > MAX_CHARS:
        raise ScriptError(f"a script is at most {MAX_CHARS} characters")
    return raw if raw.strip() else None


def wanted(desired: dict) -> list[tuple[str, str]]:
    """The scripts `desired` turns on, (key, text), in the order run."""
    out = []
    for key, switch in SCRIPTS.items():
        if desired.get(switch) is False:
            try:
                text = check(desired.get(key))
            except ScriptError:
                text = None
            if text is not None:
                out.append((key, text))
    return out


def _tag(text: str) -> str:
    """A script as a log line names it: its size and a short hash."""
    digest = hashlib.sha256(text.encode()).hexdigest()[:8]
    return f"{len(text.splitlines())} line(s), sha256 {digest}"


def run(key: str, text: str, dry_run: bool = False) -> Change:
    """Run one script to its end (at most TIMEOUT_S), as a Change: ok if it
    exits 0, else the exit status and the last line it wrote to stderr."""
    ch = Change(key, None, _tag(text))
    if dry_run:
        return ch
    try:
        done = subprocess.run([SHELL, "-c", text], capture_output=True, text=True,
                              timeout=TIMEOUT_S, stdin=subprocess.DEVNULL, check=False)
    except subprocess.TimeoutExpired:
        ch.ok, ch.error = False, f"stopped after {TIMEOUT_S} s"
        log.warning("%s (%s): %s", key, ch.now, ch.error)
        return ch
    except OSError as e:
        ch.ok, ch.error = False, str(e)
        return ch
    _log_output(key, done)
    if done.returncode != 0:
        last = (done.stderr.strip().splitlines() or [""])[-1]
        ch.ok, ch.error = False, f"exit {done.returncode}" + (f": {last}" if last else "")
    return ch


def _log_output(key: str, done: subprocess.CompletedProcess) -> None:
    for name, out in (("out", done.stdout), ("err", done.stderr)):
        for line in out.strip().splitlines()[-OUTPUT_LINES:]:
            log.info("%s %s: %s", key, name, line)


def run_all(desired: dict, dry_run: bool = False) -> list[Change]:
    """Every script `desired` turns on, in order: one failing doesn't stop
    the next."""
    return [run(key, text, dry_run) for key, text in wanted(desired)]
