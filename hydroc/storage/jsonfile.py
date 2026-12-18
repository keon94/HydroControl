# SPDX-License-Identifier: MIT
"""
hydroc.storage.jsonfile — a Section that is one JSON file: the command
line's --profile, and each file the app kept before the store, read until
it is taken in (hydroc.storage.migrate).

Written whole (hydroc.storage.files), so a reader finds the old file or
the new one. A change holds a lock in this process only: two processes
changing one file at once can still lose one's change. The stores the app
runs on are SQLite.
"""

from __future__ import annotations

import json
import os
import threading
from collections.abc import Callable

from vendors.compat import override

from hydroc.storage import files
from hydroc.storage.base import Section, StoreError


class JsonFileSection(Section):
    """The JSON object in the file at `path`."""

    def __init__(self, path: str) -> None:
        self.path = path
        self._lock = threading.Lock()

    @property
    @override
    def where(self) -> str:
        return self.path

    def exists(self) -> bool:
        return os.path.exists(self.path)

    @override
    def read(self) -> dict:
        if not self.exists():
            return {}
        try:
            with open(self.path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError) as e:
            raise StoreError(f"{self.path}: {e}") from e
        if not isinstance(data, dict):
            raise StoreError(f"{self.path}: not a JSON object")
        return data

    @override
    def update(self, change: Callable[[dict], dict]) -> dict:
        with self._lock:
            new = change(self.read())
            try:
                files.write_json(self.path, new)
            except OSError as e:
                raise StoreError(f"{self.path}: {e}") from e
        return new

    def retire(self, suffix: str) -> str:
        """Move the file aside, to its name + `suffix`. Returns where."""
        os.replace(self.path, self.path + suffix)
        return self.path + suffix
