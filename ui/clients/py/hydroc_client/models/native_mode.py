from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="NativeMode")


@_attrs_define
class NativeMode:
    """One of the machine's own modes, and the power sources it's refused on.

    Attributes:
        id (str):
        name (str):
        label (str):
        icon (str):
        desc (str):
        refused_on (list[str]):
    """

    id: str
    name: str
    label: str
    icon: str
    desc: str
    refused_on: list[str]

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        name = self.name

        label = self.label

        icon = self.icon

        desc = self.desc

        refused_on = self.refused_on

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "id": id,
                "name": name,
                "label": label,
                "icon": icon,
                "desc": desc,
                "refused_on": refused_on,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        id = d.pop("id")

        name = d.pop("name")

        label = d.pop("label")

        icon = d.pop("icon")

        desc = d.pop("desc")

        refused_on = cast(list[str], d.pop("refused_on"))

        native_mode = cls(
            id=id,
            name=name,
            label=label,
            icon=icon,
            desc=desc,
            refused_on=refused_on,
        )

        return native_mode
