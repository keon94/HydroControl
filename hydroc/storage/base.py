# SPDX-License-Identifier: MIT
"""
hydroc.storage.base — what the app asks of where it keeps things, apart
from how: a Store hands out Sections by name, and a Section is a set of
keys with JSON values, read whole and changed in one step.

The implementations: sqlite (the machine's file and each user's),
jsonfile (one JSON file: the command line's --profile, and the files from
before the store), memory (tests); and migrate, a section read from its
old JSON file until it is first written. What a concept keeps -- the profile,
the dock's state -- is a class of its own over a Section, and doesn't know
which it has.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable


class StoreError(OSError):
    """It can't be read or written. An OSError, as a failed save always
    was to the callers."""


class Section(ABC):
    """Keys with JSON values, kept together."""

    @property
    @abstractmethod
    def where(self) -> str:
        """Where it's kept, for messages."""

    @abstractmethod
    def read(self) -> dict:
        """All of it; empty if nothing was ever written. StoreError if it
        can't be read."""

    @abstractmethod
    def update(self, change: Callable[[dict], dict]) -> dict:
        """Hand a copy of it to `change` and keep what that returns, with
        nothing else writing in between. Returns what was kept; nothing
        changes if `change` raises. StoreError if it can't be written."""

    def write(self, data: dict) -> str:
        """Replace it with `data`. Returns where it's kept."""
        self.update(lambda _old: data)
        return self.where

    def adopt(self) -> bool:
        """Take in what it was kept in before the store, if anything
        (hydroc.storage.migrate). True if something was."""
        return False


class Store(ABC):
    """Sections, by name, kept in one place."""

    @abstractmethod
    def section(self, name: str) -> Section:
        """The section `name`; it needn't exist yet."""
