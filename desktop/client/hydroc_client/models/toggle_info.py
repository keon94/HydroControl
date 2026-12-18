from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="ToggleInfo")


@_attrs_define
class ToggleInfo:
    """An on/off setting the machine has. `excludes`: those the driver
    refuses on at the same time; turning this on turns them off.

        Attributes:
            id (str):
            label (str):
            excludes (list[str]):
            description (str | Unset):  Default: ''.
    """

    id: str
    label: str
    excludes: list[str]
    description: str | Unset = ""

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        label = self.label

        excludes = self.excludes

        description = self.description

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "id": id,
                "label": label,
                "excludes": excludes,
            }
        )
        if description is not UNSET:
            field_dict["description"] = description

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        id = d.pop("id")

        label = d.pop("label")

        excludes = cast(list[str], d.pop("excludes"))

        description = d.pop("description", UNSET)

        toggle_info = cls(
            id=id,
            label=label,
            excludes=excludes,
            description=description,
        )

        return toggle_info
