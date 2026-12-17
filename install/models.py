# SPDX-License-Identifier: MIT
"""The records the installer passes around."""

from __future__ import annotations

from dataclasses import dataclass, field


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


@dataclass(frozen=True)
class Skipped:
    """A tracked path the deploy left out, and why: a symlink, gone from
    the working tree, not a regular file."""
    path: str
    why: str


@dataclass
class DeployReport:
    """What a deploy did (install/deploy.py)."""
    dest: str
    copied: int = 0
    skipped: list[Skipped] = field(default_factory=list)
    stamp: dict | None = None        # build.json as written; None from a bundle
