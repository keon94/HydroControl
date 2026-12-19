from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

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
        step_w (int | Unset):  Default: 1.
    """

    id: str
    label: str
    min_w: int
    max_w: int
    description: str
    step_w: int | Unset = 1

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        label = self.label

        min_w = self.min_w

        max_w = self.max_w

        description = self.description

        step_w = self.step_w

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
        if step_w is not UNSET:
            field_dict["step_w"] = step_w

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        id = d.pop("id")

        label = d.pop("label")

        min_w = d.pop("min_w")

        max_w = d.pop("max_w")

        description = d.pop("description")

        step_w = d.pop("step_w", UNSET)

        power_limit = cls(
            id=id,
            label=label,
            min_w=min_w,
            max_w=max_w,
            description=description,
            step_w=step_w,
        )

        return power_limit
