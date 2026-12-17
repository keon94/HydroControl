# SPDX-License-Identifier: MIT
"""
hydroc.performance.tools — other programs a preset runs, for the CPU and
the GPU.

A preset may run tools for the CPU and for the GPU, any number of each,
in order: what the app has no control for (another program's settings,
e.g. LACT's profiles). Only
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

A part's tools are a setting like the others: a list of {"name", "args"}
under its key, and a switch that's True while there are none
("gpu_tools_system", the system's). Nothing reads a tool's effect back, so
it is never drift.
"""

from __future__ import annotations

import functools
import logging
import os
import shlex
import stat
import subprocess
from collections.abc import Mapping
from dataclasses import replace

from hydroc.core.models import Change
from hydroc.performance.models import Tool, ToolRun
from vendors.loader import CONFIG_DIR, ConfigError, load_checked

log = logging.getLogger(__name__)

APP_CONFIG = os.path.join(CONFIG_DIR, "app.yaml")
APP_SCHEMA = os.path.join(CONFIG_DIR, "schema", "app.yaml")
# Each part's tools' key, with the switch that turns them off, in the order run.
TOOLS = {"cpu_tools": "cpu_tools_system", "gpu_tools": "gpu_tools_system"}
MAX_TOOLS = 8               # per part
MAX_ARGS = 1000             # characters
TIMEOUT_S = 60
OUTPUT_LINES = 20           # of what a tool prints, logged
# What the scripts these replaced kept in the profile and in presets.
OLD_KEYS = ("cpu_script", "gpu_script", "cpu_script_system", "gpu_script_system")
# One tool per part, as kept before a part had a list: {old key: new key}.
SINGLE = {"cpu_tool": "cpu_tools", "gpu_tool": "gpu_tools"}


class ToolError(ValueError):
    """A tool that can't be saved or run. Says why, for the person saving it."""


def part(key: str) -> str:
    """"gpu_tools" -> "gpu", the part config/app.yaml lists its tools under."""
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


def check(key: str, raw) -> list[dict[str, str]] | None:
    """`raw` as the tools `key` runs, in order, each {"name", "args"}, or
    None for none (an empty list is none)."""
    if raw is None:
        return None
    if not isinstance(raw, list):
        raise ToolError("tools are a list of {name, args}")
    if len(raw) > MAX_TOOLS:
        raise ToolError(f"at most {MAX_TOOLS} {part(key).upper()} tools")
    return [check_one(key, t) for t in raw] or None


def check_one(key: str, raw) -> dict[str, str]:
    """`raw` as one of the tools `key` runs, {"name", "args"}. The name must
    be one config/app.yaml lists for the part; the arguments, one line a
    shell would split (they're split the same way, but never given to one)."""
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
    run: the CPU's, then the GPU's. A part whose list doesn't check out
    runs none, logged."""
    out = []
    for key, switch in TOOLS.items():
        if desired.get(switch) is not False:
            continue
        try:
            out.extend((key, t) for t in check(key, desired.get(key)) or [])
        except ToolError as e:
            log.warning("%s not run: %s", key, e)
    return out


def run(key: str, tool: Mapping[str, str], dry_run: bool = False) -> ToolRun:
    """Run one tool to its end (at most TIMEOUT_S): ok if it exits 0, else
    its exit status as the error, and in `said` the status with the last
    lines it wrote, stderr's else stdout's. Only `said` holds what it wrote:
    the error goes wherever an apply's changes go (its status is an open
    GET), `said` only to the guarded /api/tools/runs."""
    ran = ToolRun(key, tool["name"], tool["args"])
    found = _find(key, tool["name"])
    path = _installed(found) if found is not None else None
    if path is None:
        return _failed(ran, f"{tool['name']} isn't installed where only root can change it")
    if dry_run:
        return ran
    argv = [path, *found.args, *shlex.split(tool["args"])]
    try:
        done = subprocess.run(argv, capture_output=True, text=True, timeout=TIMEOUT_S,
                              stdin=subprocess.DEVNULL, cwd="/", check=False)
    except subprocess.TimeoutExpired:
        log.warning("%s (%s): stopped after %d s", key, tool["name"], TIMEOUT_S)
        return _failed(ran, f"stopped after {TIMEOUT_S} s")
    except OSError as e:
        return _failed(ran, str(e))
    _log_output(key, done)
    if done.returncode == 0:
        return ran
    lines = (done.stderr.strip() or done.stdout.strip()).splitlines()[-OUTPUT_LINES:]
    status = f"exit {done.returncode}"
    return replace(ran, ok=False, error=status, said="\n".join([status, *lines]))


def _failed(ran: ToolRun, why: str) -> ToolRun:
    return replace(ran, ok=False, error=why, said=why)


def _log_output(key: str, done: subprocess.CompletedProcess) -> None:
    for name, out in (("out", done.stdout), ("err", done.stderr)):
        for line in out.strip().splitlines()[-OUTPUT_LINES:]:
            log.info("%s %s: %s", key, name, line)


class ToolRuns:
    """Runs the tools an apply turns on, and keeps how each last went, so
    the app can show what went wrong beside the tool. Kept in memory: every
    boot runs them again."""

    def __init__(self) -> None:
        self._last: dict[str, list[ToolRun]] = {}

    def run_all(self, desired: dict, dry_run: bool = False) -> list[Change]:
        """Every tool `desired` turns on, in order: one failing doesn't stop
        the next. A part whose tools it names forgets how the ones before
        went."""
        runs = [run(key, tool, dry_run) for key, tool in wanted(desired)]
        if not dry_run:
            for key, switch in TOOLS.items():
                if switch in desired:
                    self._last[key] = [r for r in runs if r.key == key]
        return [r.change() for r in runs]

    def last(self) -> dict[str, list[dict]]:
        """How each part's tools last went, in the order run, as the app
        shows it."""
        return {k: [{"name": r.name, "args": r.args, "ok": r.ok, "said": r.said} for r in rs]
                for k, rs in self._last.items() if rs}


def upgrade(profile: dict) -> dict:
    """`profile` (a copy if changed) as tools keep it now, in it and in its
    presets: without the shell scripts tools replaced, which never run
    again, and with a part's one tool of before as its list."""
    def clean(d):
        if not isinstance(d, dict):
            return d
        out = {k: v for k, v in d.items() if k not in OLD_KEYS and k not in SINGLE
               and k.removesuffix("_system") not in SINGLE}
        for old, new in SINGLE.items():
            if isinstance(d.get(old), dict) and new not in d:
                out[new] = [d[old]]
            if f"{old}_system" in d and f"{new}_system" not in d:
                out[f"{new}_system"] = d[f"{old}_system"]
        return out

    def clean_preset(raw):
        out = clean(raw)
        if isinstance(out, dict) and isinstance(out.get("cooling"), dict):
            out["cooling"] = {c: clean(b) for c, b in out["cooling"].items()}
        return out

    out = clean(profile)
    if isinstance(out.get("presets"), list):
        out["presets"] = [clean_preset(r) for r in out["presets"]]
    return out if out != profile else profile
