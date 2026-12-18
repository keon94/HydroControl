from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="Interval")


@_attrs_define
class Interval:
    """How often a source is read, in ms, and the bounds.

    Attributes:
        ms (int):
        min_ms (int):
        max_ms (int):
        default_ms (int):
    """

    ms: int
    min_ms: int
    max_ms: int
    default_ms: int

    def to_dict(self) -> dict[str, Any]:
        ms = self.ms

        min_ms = self.min_ms

        max_ms = self.max_ms

        default_ms = self.default_ms

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "ms": ms,
                "min_ms": min_ms,
                "max_ms": max_ms,
                "default_ms": default_ms,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        ms = d.pop("ms")

        min_ms = d.pop("min_ms")

        max_ms = d.pop("max_ms")

        default_ms = d.pop("default_ms")

        interval = cls(
            ms=ms,
            min_ms=min_ms,
            max_ms=max_ms,
            default_ms=default_ms,
        )

        return interval
