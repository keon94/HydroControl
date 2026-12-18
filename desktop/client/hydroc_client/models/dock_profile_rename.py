from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="DockProfileRename")


@_attrs_define
class DockProfileRename:
    """
    Attributes:
        name (str):
        to (str):
    """

    name: str
    to: str

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        to = self.to

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
                "to": to,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        name = d.pop("name")

        to = d.pop("to")

        dock_profile_rename = cls(
            name=name,
            to=to,
        )

        return dock_profile_rename
