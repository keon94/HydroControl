# SPDX-License-Identifier: MIT
"""What the UI is told about the settings that sit on top of a mode: CPU
and GPU power, the CPU's temperature limit, and its frequency range. Each is the system's until
the user takes it (hydroc.core.hardware.GROUPS); the shapes and limits are
the machine's. The fan curves are hydroc.fans'.
"""

from __future__ import annotations

from dataclasses import asdict

from hydroc.core.hardware import GROUP, GROUPS, is_system
from hydroc.core.machine import read_capability
from vendors.protocols import MachineProtocol


def carried(profile: dict) -> dict:
    """The user's groups from `profile`, to go with a mode
    change: the firmware resets what the mode sets, and these are written
    again after it. Nothing of a group that's the system's."""
    out = {}
    for g in GROUPS:
        if not is_system(g, profile):
            out[g.switch] = False
            out.update({k: profile[k] for k in g.keys if k in profile})
    return out


def status(m: MachineProtocol | None, profile: dict) -> dict:
    """GET /api/power: each group's limits, the profile's switch, and why a
    machine lacks one."""
    out = {}
    for g, read in ((GROUP["cpu_power"], lambda: m.cpu_power()),
                    (GROUP["cpu_temp_limit"], lambda: m.cpu_temp_limit()),
                    (GROUP["gpu_power"], lambda: m.gpu_power()),
                    (GROUP["cpu_freq"], lambda: m.cpu_freq())):
        spec, why = read_capability(m, g.capability, read)
        out[g.capability] = {"supported": spec is not None, "why": why,
                             "system": is_system(g, profile),
                             "spec": asdict(spec) if spec is not None else None}
    return out
