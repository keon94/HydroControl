# SPDX-License-Identifier: MIT
"""What stands between the user and a working window, and what the status page
says about it.

Deliberately narrower than `doctor`. "Running as root" is not a user problem
here -- the daemon runs as root, this window does not. RGB devices being absent
is not a reason to refuse to start. Only what prevents, or visibly degrades, a
launch appears.
"""

from __future__ import annotations

import subprocess

from desktop.window.models import Action, Check, LaunchReport, LaunchState

# Checks that need root are UNKNOWN to this window, not failed -- diagnose()
# marks those -- and these three say nothing about whether a launch works.
IGNORED = frozenset({"running as root", "hwmon sensors", "battery charge modes"})


def polkit_agent_running() -> bool:
    """Is there anything in this session that can show an auth dialog?

    Without an agent, pkexec fails with a message a newcomer cannot act on, or
    appears to do nothing. Polkit offers no call to ask, so this looks at the
    processes; when it cannot tell, it does not cry wolf.
    """
    try:
        out = subprocess.run(["pgrep", "-af", "polkit"], capture_output=True,
                             text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return True
    return "agent" in out.stdout.lower()


def launch_report() -> LaunchReport:
    """Run the health check as this user and sort what it found. Takes a
    second or two: call it off the UI thread."""
    try:
        from engine.core.hardware import Hardware
        from engine.support.health import diagnose
        found = diagnose(Hardware())
    except Exception as e:                           # noqa: BLE001
        return LaunchReport(error=f"could not run the self-check: {e}")
    return sort_findings(found)


def sort_findings(found: list[dict]) -> LaunchReport:
    """diagnose()'s records by how they stand in the way. Pure."""
    from engine.support.health import REPAIR_MODPROBE, REPAIR_MODULE
    fatal, blockers, degraded = None, [], []
    for c in found:
        if c["optional"] or c["ok"] or c.get("unknown") or c["name"] in IGNORED:
            continue
        if c["name"] == "supported model":
            fatal = Check.of(c)
        elif c.get("repair") in (REPAIR_MODULE, REPAIR_MODPROBE) \
                or c["name"].startswith("acpi_call"):
            blockers.append(Check.of(c))
        else:
            degraded.append(Check.of(c))
    return LaunchReport(fatal=fatal, blockers=tuple(blockers), degraded=tuple(degraded))


def launch_state(rep: LaunchReport, polkit: bool = True) -> LaunchState:
    """What the status page should say. Pure, so the table a newcomer meets
    first can be tested without a display."""
    if rep.fatal:                     # wrong machine: nothing to repair, unsafe to run
        return LaunchState(title="This machine isn't supported",
                           detail=f"{rep.fatal.detail}.\n\n{rep.fatal.remedy}".strip())
    fixable = [c for c in rep.blockers if c.repair]
    if fixable:
        return LaunchState(title="Something needs repairing", detail=fixable[0].told,
                           primary="Repair and start", action=Action.REPAIR)
    if rep.blockers:                  # only the user can fix it: a missing package
        return LaunchState(title="A required piece is missing", detail=rep.blockers[0].told)
    return LaunchState(
        title="OpenChassis is not running",
        detail="The background service holds the fans, power limits and lighting. "
               "It needs to be started before this window has anything to show.",
        primary="Start OpenChassis", action=Action.START,
        extra="\n\n".join(_notes(rep, polkit)) or None)


def _notes(rep: LaunchReport, polkit: bool) -> list[str]:
    """What is worth knowing before pressing Start."""
    notes = []
    if rep.degraded:
        notes.append("Some hardware is unavailable and those controls will be hidden: "
                     + ", ".join(c.name for c in rep.degraded))
    if not polkit:
        notes.append("No authentication agent seems to be running in this session, so "
                     "the permission prompt may not appear. If nothing happens, start it "
                     "from a terminal with:\nsudo systemctl start openchassis-server")
    return notes


def describe_launch() -> LaunchState:
    """The status page's words for this machine now. Blocks: off the UI thread."""
    return launch_state(launch_report(), polkit_agent_running())
