from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="PowerLimit")


@_attrs_define
class PowerLimit:
    """One of the CPU's power limits, by the machine's id.

    Attributes:
        id (str):
        label (str):
        min_w (int):
        max_w (int):
        description (str):
    """

    id: str
    label: str
    min_w: int
    max_w: int
    description: str

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        label = self.label

        min_w = self.min_w

        max_w = self.max_w

        description = self.description

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "id": id,
                "label": label,
                "min_w": min_w,
                "max_w": max_w,
                "description": description,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        id = d.pop("id")

        label = d.pop("label")

        min_w = d.pop("min_w")

        max_w = d.pop("max_w")

        description = d.pop("description")

        power_limit = cls(
            id=id,
            label=label,
            min_w=min_w,
            max_w=max_w,
            description=description,
        )

        return power_limit
