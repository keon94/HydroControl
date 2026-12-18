from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="Priming")


@_attrs_define
class Priming:
    """The fill routine, running: how far along, in seconds.

    Attributes:
        elapsed_s (float):
        total_s (float):
    """

    elapsed_s: float
    total_s: float

    def to_dict(self) -> dict[str, Any]:
        elapsed_s = self.elapsed_s

        total_s = self.total_s

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "elapsed_s": elapsed_s,
                "total_s": total_s,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        elapsed_s = d.pop("elapsed_s")

        total_s = d.pop("total_s")

        priming = cls(
            elapsed_s=elapsed_s,
            total_s=total_s,
        )

        return priming
