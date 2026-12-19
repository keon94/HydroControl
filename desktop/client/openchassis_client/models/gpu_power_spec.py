from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="GpuPowerSpec")


@_attrs_define
class GpuPowerSpec:
    """The GPU's power offset on its base; the base where it was read.

    Attributes:
        min_w (int):
        max_w (int):
        base_w (int | None | Unset):
        note (str | Unset):  Default: ''.
    """

    min_w: int
    max_w: int
    base_w: int | None | Unset = UNSET
    note: str | Unset = ""

    def to_dict(self) -> dict[str, Any]:
        min_w = self.min_w

        max_w = self.max_w

        base_w: int | None | Unset
        if isinstance(self.base_w, Unset):
            base_w = UNSET
        else:
            base_w = self.base_w

        note = self.note

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "min_w": min_w,
                "max_w": max_w,
            }
        )
        if base_w is not UNSET:
            field_dict["base_w"] = base_w
        if note is not UNSET:
            field_dict["note"] = note

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        min_w = d.pop("min_w")

        max_w = d.pop("max_w")

        def _parse_base_w(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        base_w = _parse_base_w(d.pop("base_w", UNSET))

        note = d.pop("note", UNSET)

        gpu_power_spec = cls(
            min_w=min_w,
            max_w=max_w,
            base_w=base_w,
            note=note,
        )

        return gpu_power_spec
