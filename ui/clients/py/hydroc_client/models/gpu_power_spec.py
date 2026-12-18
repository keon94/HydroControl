from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="GpuPowerSpec")


@_attrs_define
class GpuPowerSpec:
    """How far the GPU's power can be taken down from its base.

    Attributes:
        min_w (int):
        max_w (int):
        base_w (int):
        note (str | Unset):  Default: ''.
    """

    min_w: int
    max_w: int
    base_w: int
    note: str | Unset = ""

    def to_dict(self) -> dict[str, Any]:
        min_w = self.min_w

        max_w = self.max_w

        base_w = self.base_w

        note = self.note

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "min_w": min_w,
                "max_w": max_w,
                "base_w": base_w,
            }
        )
        if note is not UNSET:
            field_dict["note"] = note

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        min_w = d.pop("min_w")

        max_w = d.pop("max_w")

        base_w = d.pop("base_w")

        note = d.pop("note", UNSET)

        gpu_power_spec = cls(
            min_w=min_w,
            max_w=max_w,
            base_w=base_w,
            note=note,
        )

        return gpu_power_spec
