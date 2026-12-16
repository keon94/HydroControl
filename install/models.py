# SPDX-License-Identifier: MIT
"""The records the installer passes around."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Package:
    """A DKMS package: the stock driver source per kernel, plus one machine."""
    module: str
    version: str
    files: dict[str, bytes]          # name -> contents
    machine: str                     # the machine file it adds, as in patches/

    @property
    def src(self) -> str:
        return f"/usr/src/{self.module}-{self.version}"

    @staticmethod
    def mode(name: str) -> int:
        return 0o755 if name == "prepare.py" else 0o644
