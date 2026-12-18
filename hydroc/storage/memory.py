# SPDX-License-Identifier: MIT
"""
hydroc.storage.memory — Store and Section in memory, gone with the
process: for tests, and anything that should run without touching disk.
"""

from __future__ import annotations

import copy
import threading
from collections.abc import Callable

from vendors.compat import override

from hydroc.storage.base import Section, Store


class MemoryStore(Store):
    """Sections in a dict; the same section for the same name."""

    def __init__(self) -> None:
        self._sections: dict[str, MemorySection] = {}
        self._lock = threading.Lock()

    @override
    def section(self, name: str) -> MemorySection:
        with self._lock:
            return self._sections.setdefault(name, MemorySection(name))


class MemorySection(Section):
    """A dict, copied in and out so no caller holds the kept one."""

    def __init__(self, name: str = "memory") -> None:
        self._name = name
        self._data: dict = {}
        self._lock = threading.Lock()

    @property
    @override
    def where(self) -> str:
        return f"memory#{self._name}"

    @override
    def read(self) -> dict:
        with self._lock:
            return copy.deepcopy(self._data)

    @override
    def update(self, change: Callable[[dict], dict]) -> dict:
        with self._lock:
            new = change(copy.deepcopy(self._data))
            self._data = copy.deepcopy(new)
        return new
