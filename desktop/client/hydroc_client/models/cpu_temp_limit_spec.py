from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="CpuTempLimitSpec")


@_attrs_define
class CpuTempLimitSpec:
    """How far below its maximum (TjMax) the CPU may be made to slow
    itself, in °C; the label and description are the machine's.

        Attributes:
            label (str):
            description (str):
            min_c (int):
            max_c (int):
            note (str | Unset):  Default: ''.
    """

    label: str
    description: str
    min_c: int
    max_c: int
    note: str | Unset = ""

    def to_dict(self) -> dict[str, Any]:
        label = self.label

        description = self.description

        min_c = self.min_c

        max_c = self.max_c

        note = self.note

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "label": label,
                "description": description,
                "min_c": min_c,
                "max_c": max_c,
            }
        )
        if note is not UNSET:
            field_dict["note"] = note

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        label = d.pop("label")

        description = d.pop("description")

        min_c = d.pop("min_c")

        max_c = d.pop("max_c")

        note = d.pop("note", UNSET)

        cpu_temp_limit_spec = cls(
            label=label,
            description=description,
            min_c=min_c,
            max_c=max_c,
            note=note,
        )

        return cpu_temp_limit_spec
