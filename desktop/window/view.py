# SPDX-License-Identifier: MIT
"""The web view, and the address of the page it loads."""

from __future__ import annotations

from gi.repository import WebKit

from desktop.consts_shell import URL
from desktop.window.gpu import drawn_on_cpu


def make_view(content: WebKit.UserContentManager) -> WebKit.WebView:
    """The web view the page loads in."""
    return WebKit.WebView(user_content_manager=content)


def app_url() -> str:
    """The page's address, carrying the daemon's POST token when we can read it.

    In the fragment, which the page reads and the browser never sends, so the
    token stays out of server logs and request lines. The daemon hands the
    token file to whoever is at the keyboard (engine/security/apitoken.py);
    without it the page still loads, read-only.
    """
    from engine.security.apitoken import read_token
    frag = []
    token = read_token()
    if token:
        frag.append(f"t={token}")
    if drawn_on_cpu():
        frag.append("lite=1")                # every frame of motion costs CPU: the page drops it
    return f"{URL}#{'&'.join(frag)}" if frag else URL
