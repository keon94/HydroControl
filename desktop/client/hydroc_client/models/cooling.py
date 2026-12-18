from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="Cooling")


@_attrs_define
class Cooling:
    """
    Attributes:
        id (str):
        label (str):
        icon (str):
        name (str):
    """

    id: str
    label: str
    icon: str
    name: str

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        label = self.label

        icon = self.icon

        name = self.name

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "id": id,
                "label": label,
                "icon": icon,
                "name": name,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        id = d.pop("id")

        label = d.pop("label")

        icon = d.pop("icon")

        name = d.pop("name")

        cooling = cls(
            id=id,
            label=label,
            icon=icon,
            name=name,
        )

        return cooling
