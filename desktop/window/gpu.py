# SPDX-License-Identifier: MIT
"""The environment WebKit needs on this machine's GPUs, set before it starts.

WebKitGTK shares rendered frames between its web process and the UI process
as DMA-BUFs. On NVIDIA that buffer sharing goes wrong: the window comes up
correct and then, minutes later, turns into horizontal streaks of stale video
memory with visible vertical seams -- content read back with the wrong stride,
then frozen, because no new frame ever lands.

It matters to this project specifically, because our own Graphics mode switch
causes it: dGPU-only removes the iGPU from the PCI bus (docs/guide.md, "GPU mode"),
leaving NVIDIA as the only render node. Falling back to shared memory costs a
little CPU on a 1 Hz dashboard and nothing anyone will see.

Nothing here imports GTK or WebKit: it has to run before either starts.
"""

from __future__ import annotations

import glob
import os
from collections.abc import Mapping

DMABUF_OFF = "WEBKIT_DISABLE_DMABUF_RENDERER"


def render_nodes() -> list[tuple[str, str]]:
    """Every DRM render node and the kernel driver behind it.

    Render nodes rather than card nodes: a render node is exactly what a
    client like WebKit opens to draw with. Unreadable entries are skipped
    rather than raised -- a diagnosis this window makes about itself must never
    be the reason it fails to open.
    """
    found = []
    for node in sorted(glob.glob("/dev/dri/renderD*")):
        name = os.path.basename(node)
        try:
            with open(f"/sys/class/drm/{name}/device/uevent", encoding="utf-8") as fh:
                for line in fh:
                    if line.startswith("DRIVER="):
                        found.append((name, line.strip().split("=", 1)[1]))
                        break
        except OSError:
            continue
    return found


def webkit_env(nodes: list[tuple[str, str]], environ: Mapping[str, str]) -> dict[str, str]:
    """What to add to the environment before WebKit starts. Pure.

    Only when NVIDIA is the sole thing to render on: the case seen to fail,
    and the one our own dGPU-only mode creates. A hybrid machine keeps the fast
    path. A value the user set is the override, in either direction.
    """
    if DMABUF_OFF in environ:
        return {}
    if not nodes or any(driver != "nvidia" for _name, driver in nodes):
        return {}
    return {DMABUF_OFF: "1"}


def apply_webkit_env() -> dict[str, str]:
    """Apply webkit_env() to this process. Returns what it changed."""
    try:
        env = webkit_env(render_nodes(), os.environ)
    except Exception:                                # noqa: BLE001
        return {}
    os.environ.update(env)
    return env


def drawn_on_cpu() -> bool:
    """WebKit draws on the CPU here, so every frame of motion costs there."""
    return bool(os.environ.get(DMABUF_OFF))
