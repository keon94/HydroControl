# SPDX-License-Identifier: MIT
"""
engine.apply — the saved settings, put back into the hardware.

Almost nothing the machine holds survives a power cycle or a sleep, so the
server puts the saved profile back at boot and after every resume (the
"apply" service, below), and `engine.cli apply` does the same by hand.

What is applied: the EC settings (Hardware.apply), then the lightbar, which
is its own device and not EC state, then the lock keys. Before any of it,
what the hardware held is recorded (engine.core.found), so it stays
answerable which settings survived on their own.
"""

from __future__ import annotations

import logging
import os
import time
from collections.abc import Callable

from engine.core import found
from engine.core.events import Hub
from engine.core.models import Applied
from engine.core.services import Service

log = logging.getLogger("openchassis.apply")

# On tmpfs, so it's gone at every boot: there, it says this boot's apply
# has been done, and a restart of the server doesn't do it again.
BOOT_MARK = "/run/openchassis/applied-this-boot"
# The first start this boot is called "boot" only this soon after it. Later
# (the server first started by an install or by hand) it's "start": what
# found.py records at "boot" is what survived a power cycle, and that mustn't
# be a reading taken hours after one.
BOOT_WINDOW_S = 300


def uptime_s() -> float | None:
    try:
        with open("/proc/uptime") as fh:
            return float(fh.read().split()[0])
    except (OSError, ValueError, IndexError):
        return None


def apply_saved(hw, profile: dict, source: str, reason: str,
                dry_run: bool = False) -> Applied:
    """Put `profile` into the hardware, all of it this process can reach."""
    out = Applied(reason, source)

    # Read the hardware BEFORE writing to it. Everything below overwrites what
    # the machine came up with, which is correct -- and is also why nobody could
    # answer whether any given setting had survived. See engine/core/found.py.
    if not dry_run:
        rec = found.capture(hw, profile, reason)
        if rec["differences"]:
            out.lines.append(f"found at {reason}, before applying:")
            for d in rec["differences"]:
                out.lines.append(f"  {d['setting']}: hardware had {d['found']!r}, "
                                 f"profile wants {d['intent']!r}")

    out.changes = hw.apply(profile, dry_run=dry_run)
    if not out.changes:
        out.lines.append(f"nothing to do -- hardware already matches {source}")
    else:
        out.lines.append(f"{'would apply' if dry_run else 'applied'} from {source}:")
        out.lines.extend(f"  {c}" for c in out.changes)
    out.ok = all(c.ok for c in out.changes)
    if dry_run:
        return out

    # The lightbar is not an EC setting, so Hardware.apply() cannot reach it --
    # it is the light bar's own adapter. Without this it comes up dark after every power
    # cycle and nothing ever restores it.
    from engine.battery import dimming as batterylight, supplies
    from engine.lighting import rgb
    # Battery lighting owns the bar while unplugged: lighting it from the
    # profile here would undo that at every boot and resume on battery.
    ext = supplies.on_external_power()
    over = batterylight.lightbar_override(profile, ext is False)
    res = rgb.apply_lightbar_profile({**profile, **over} if over else profile)
    if res.get("skipped"):
        out.lines.append(f"  lightbar: skipped -- {res.get('error')}")
    elif res.get("ok"):
        out.lines.append(f"  lightbar: {profile.get('lightbar_mode', 'static')}")
    else:
        out.ok = False
        out.warnings.append(f"  lightbar: FAILED -- {res.get('error')}")

    # Lock keys are not EC state either -- they belong to whoever reads the
    # keyboard. On a VT that is the kernel; once a compositor holds it, only
    # Hyprland's state can be verified, so any other is left to its own default
    # (lockkeys.unreadable_owner). A compositor starting later resets them,
    # which the server's SessionWatcher covers.
    #
    # A lock key that did not take is a warning, not a failed apply: it is a
    # desktop convenience, and a failed apply reads as "the hardware
    # settings did not apply" when every one of them did.
    from engine.keyboard import lockkeys
    boot = lockkeys.apply_at_boot(profile)
    if boot["skipped"]:
        out.lines.append(f"  lock keys: left alone -- {boot['skipped']}")
    for r in boot["results"]:
        if r["ok"]:
            out.lines.append(f"  {r['lock']} lock: {'on' if r['now'] else 'off'}")
        else:
            out.warnings.append(f"  {r['lock']} lock: warning -- {r['error']}")
    return out


class ApplyService(Service):
    """The saved settings, put back at boot and on waking.

    Both run on the events hub's worker, in turn with its subscribers and
    ahead of those added after this: the presets and the power watcher
    act on hardware that has its settings back.
    """

    name = "apply"

    def __init__(self, hub: Hub, apply: Callable[[str], Applied],
                 mark: str = BOOT_MARK) -> None:
        self.hub, self.apply, self.mark = hub, apply, mark
        self.last: dict | None = None

    def start(self) -> None:
        self.hub.on_start(self.at_start)
        self.hub.on_resume(lambda: self.run("resume"))

    def at_start(self) -> None:
        if os.path.exists(self.mark):
            log.info("apply: done once this boot; a restart doesn't apply again")
            return
        up = uptime_s()
        self.run("boot" if up is not None and up < BOOT_WINDOW_S else "start")
        try:
            os.makedirs(os.path.dirname(self.mark), exist_ok=True)
            with open(self.mark, "w"):
                pass
        except OSError as e:
            log.warning("apply: can't mark this boot's apply done (%s); "
                        "a restart will apply again", e)

    def run(self, reason: str) -> None:
        at = time.time()
        try:
            r = self.apply(reason)
        except (Exception, SystemExit) as e:                 # noqa: BLE001
            log.exception("apply at %s: failed: %s", reason, e)
            self.last = {"reason": reason, "at": at, "ok": False, "error": str(e)}
            return
        for line in r.lines:
            log.info("apply at %s: %s", reason, line.strip())
        for line in r.warnings:
            log.warning("apply at %s: %s", reason, line.strip())
        self.last = {"reason": reason, "at": at, "ok": r.ok,
                     "changes": [str(c) for c in r.changes]}

    def status(self) -> dict:
        return {"last": self.last}
