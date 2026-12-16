# SPDX-License-Identifier: MIT
"""What the oldest Python this supports (3.10) lacks. Each name goes once
the floor in pyproject.toml reaches the version that has it."""

try:
    from typing import override                  # 3.12
except ImportError:                              # pragma: no cover -- 3.10, 3.11
    def override(method):
        """Marks a method as overriding its base's; type checkers hold it
        to that. At runtime it only sets __override__, as 3.12's does."""
        try:
            method.__override__ = True
        except (AttributeError, TypeError):
            pass
        return method

__all__ = ["override"]
