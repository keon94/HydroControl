# SPDX-License-Identifier: MIT
"""
engine.storage.jsonfile — a Section that is one JSON file: the command
line's --profile, and a profile exported or imported.

Written whole (engine.storage.files), so a reader finds the old file or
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

from engine.storage import files
from engine.storage.base import Section, StoreError


class JsonFileSection(Section):
    """The JSON object in the file at `path`."""

    def __init__(self, path: str) -> None:
        self.path = path
        self._lock = threading.Lock()

    @property
    @override
    def where(self) -> str:
        return self.path

    @override
    def read(self) -> dict:
        if not os.path.exists(self.path):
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
