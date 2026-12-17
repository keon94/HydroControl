# SPDX-License-Identifier: MIT
"""
hydroc.performance.tools — other programs a preset runs, for the CPU and
the GPU.

A preset may run a tool for the CPU and one for the GPU: what the app has
no control for (another program's settings, e.g. LACT's profiles). Only
the tools config/app.yaml lists for that part can be run: the file is
installed with the app, owned by root, and nothing the API takes changes
it. A preset names one and gives the arguments that follow the tool's own
fixed ones; it never names a path, and nothing goes through a shell, so
the arguments are only ever arguments.

The service runs the tool as root, every time the settings holding it are
applied (a preset put in force, at boot and on waking), after the mode
(which may reset what it sets) and before the app's own overrides, so
those have the last word. It runs only from a file, in directories, that
root alone can change.

A tool is a setting like the others: {"name", "args"} under its key, and
a switch that's True while it's off ("gpu_tool_system", the system's: no
tool). Nothing reads a tool's effect back, so it is never drift.
"""

from __future__ import annotations

import functools
import logging
import os
import shlex
import stat
import subprocess
from collections.abc import Mapping

from hydroc.core.models import Change
from hydroc.performance.models import Tool
from vendors.loader import CONFIG_DIR, ConfigError, load_checked

log = logging.getLogger(__name__)

APP_CONFIG = os.path.join(CONFIG_DIR, "app.yaml")
APP_SCHEMA = os.path.join(CONFIG_DIR, "schema", "app.yaml")
# Each tool's key, with the switch that turns it off, in the order run.
TOOLS = {"cpu_tool": "cpu_tool_system", "gpu_tool": "gpu_tool_system"}
MAX_ARGS = 1000             # characters
TIMEOUT_S = 60
OUTPUT_LINES = 20           # of what a tool prints, logged
# What the scripts these replaced kept in the profile and in presets.
OLD_KEYS = ("cpu_script", "gpu_script", "cpu_script_system", "gpu_script_system")


class ToolError(ValueError):
    """A tool that can't be saved or run. Says why, for the person saving it."""


def part(key: str) -> str:
    """"gpu_tool" -> "gpu", the part config/app.yaml lists its tools under."""
    return key.split("_")[0]


@functools.cache
def supported(path: str = APP_CONFIG, schema: str = APP_SCHEMA) -> dict[str, tuple[Tool, ...]]:
    """The tools each part may run, by part, as config/app.yaml lists them.
    None for every part, logged, if the file can't be read or isn't valid:
    the service still starts."""
    try:
        doc = load_checked(path, schema)
    except ConfigError as e:
        log.error("no tools: %s", e)
        return {}
    return {p: tuple(Tool(t["name"], tuple(t["paths"]), tuple(t["args"]))
                     for t in doc[p]["supported_tools"]) for p in doc}


def _find(key: str, name: str) -> Tool | None:
    return next((t for t in supported().get(part(key), ()) if t.name == name), None)


def check(key: str, raw) -> dict[str, str] | None:
    """`raw` as the tool `key` runs, {"name", "args"}, or None for none.
    The name must be one config/app.yaml lists for the part; the
    arguments, one line a shell would split (they're split the same way,
    but never given to one)."""
    if raw is None:
        return None
    if not isinstance(raw, Mapping) or not isinstance(raw.get("name"), str) \
            or not isinstance(raw.get("args", ""), str):
        raise ToolError("a tool is {name, args}, both text")
    name, args = raw["name"], raw.get("args", "").strip()
    if _find(key, name) is None:
        raise ToolError(f"{name!r} isn't a {part(key).upper()} tool the app runs")
    if len(args) > MAX_ARGS or "\0" in args or "\n" in args:
        raise ToolError(f"a tool's arguments are one line of at most {MAX_ARGS} characters")
    try:
        shlex.split(args)
    except ValueError as e:
        raise ToolError(f"the arguments don't split: {e}") from None
    return {"name": name, "args": args}


def offered() -> dict[str, list[str]]:
    """The tools each part can run on this machine, by name: those listed
    whose program is installed where root alone can change it."""
    out = {}
    for p, tools in supported().items():
        out[p] = [t.name for t in tools if _installed(t) is not None]
    return out


def _installed(tool: Tool) -> str | None:
    """The first of the tool's paths that exists and that root alone can
    change, or None."""
    for path in tool.paths:
        if os.path.exists(path) and _untrusted(path) is None:
            return path
    return None


def _untrusted(path: str) -> str | None:
    """Why `path` can't be run as root, or None: it must be a file, and it,
    what it links to and every directory above either must be owned by
    root and writable by no one else."""
    real = os.path.realpath(path)
    if not os.path.isfile(real):
        return f"{path} isn't a file"
    for p in dict.fromkeys([real, *_parents(path), *_parents(real)]):
        st = os.stat(p)
        if st.st_uid != 0 or st.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
            return f"{p} can be changed by others than root"
    return None


def _parents(path: str) -> list[str]:
    out, p = [], os.path.dirname(os.path.abspath(path))
    while True:
        out.append(p)
        if p == os.path.dirname(p):
            return out
        p = os.path.dirname(p)


def wanted(desired: dict) -> list[tuple[str, dict[str, str]]]:
    """The tools `desired` turns on, (key, {"name", "args"}), in the order
    run. One that doesn't check out is left out, logged."""
    out = []
    for key, switch in TOOLS.items():
        if desired.get(switch) is not False:
            continue
        try:
            tool = check(key, desired.get(key))
        except ToolError as e:
            log.warning("%s not run: %s", key, e)
            continue
        if tool is not None:
            out.append((key, tool))
    return out


def run(key: str, tool: Mapping[str, str], dry_run: bool = False) -> Change:
    """Run one tool to its end (at most TIMEOUT_S), as a Change: ok if it
    exits 0, else the exit status and the last line it wrote to stderr."""
    ch = Change(key, None, f"{tool['name']} {tool['args']}".strip())
    found = _find(key, tool["name"])
    path = _installed(found) if found is not None else None
    if path is None:
        ch.ok, ch.error = False, f"{tool['name']} isn't installed where only root can change it"
        return ch
    if dry_run:
        return ch
    argv = [path, *found.args, *shlex.split(tool["args"])]
    try:
        done = subprocess.run(argv, capture_output=True, text=True, timeout=TIMEOUT_S,
                              stdin=subprocess.DEVNULL, cwd="/", check=False)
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
    """Every tool `desired` turns on, in order: one failing doesn't stop
    the next."""
    return [run(key, tool, dry_run) for key, tool in wanted(desired)]


def drop_scripts(profile: dict) -> dict:
    """`profile` (a copy if changed) without the shell scripts that tools
    replaced, in it and in its presets: they never run again."""
    def clean(d):
        return {k: v for k, v in d.items() if k not in OLD_KEYS} if isinstance(d, dict) else d

    def clean_preset(raw):
        out = clean(raw)
        if isinstance(out, dict) and isinstance(out.get("cooling"), dict):
            out["cooling"] = {c: clean(b) for c, b in out["cooling"].items()}
        return out

    out = clean(profile)
    if isinstance(out.get("presets"), list):
        out["presets"] = [clean_preset(r) for r in out["presets"]]
    return out if out != profile else profile
