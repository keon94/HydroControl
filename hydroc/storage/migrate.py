# SPDX-License-Identifier: MIT
"""
hydroc.storage.migrate — a section that was a JSON file before the store.

Until it is first written it reads that file, so nothing is lost while an
older install's files are still there. The first write starts from the
file's contents, and once it commits the file is moved aside (.bak), kept
for the owner and never read again. The profile is taken in when the
service starts (Section.adopt); the rest on their next write -- the boot
capture at every boot, the dock's state on its next connect.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from vendors.compat import override

from hydroc.storage.base import Section, StoreError
from hydroc.storage.jsonfile import JsonFileSection

log = logging.getLogger("hydroc.storage")

LEGACY_SUFFIX = ".bak"


class MigratingSection(Section):
    """`section`, read from `legacy` while it is empty."""

    def __init__(self, section: Section, legacy: JsonFileSection) -> None:
        self._section = section
        self._legacy = legacy

    @property
    @override
    def where(self) -> str:
        return self._section.where

    @override
    def read(self) -> dict:
        data = self._section.read()
        if data or not self._legacy.exists():
            return data
        return self._legacy.read()

    @override
    def update(self, change: Callable[[dict], dict]) -> dict:
        taken: list[bool] = []

        def from_legacy(old: dict) -> dict:
            if not old and self._legacy.exists():
                old = self._legacy_data()
                taken.append(bool(old))
            return change(old)

        new = self._section.update(from_legacy)
        if any(taken):
            self._retire()
        return new

    @override
    def adopt(self) -> bool:
        if not self._legacy.exists() or self._section.read():
            return False
        self.update(lambda data: data)
        return not self._legacy.exists()

    def _retire(self) -> None:
        """The old file moved aside, now its contents are kept. If it can't
        be, it stays, and is never read again: the section isn't empty."""
        try:
            kept = self._legacy.retire(LEGACY_SUFFIX)
        except OSError as e:
            log.warning("%s: taken into %s, but left where it is: %s",
                        self._legacy.where, self.where, e)
            return
        log.info("%s taken into %s; the file kept as %s", self._legacy.where, self.where, kept)

    def _legacy_data(self) -> dict:
        """The old file's contents; empty, with a warning, if it can't be
        read, so a broken file never stops the section being written."""
        try:
            return self._legacy.read()
        except StoreError as e:
            log.warning("%s: not taken into %s: %s", self._legacy.where, self.where, e)
            return {}
