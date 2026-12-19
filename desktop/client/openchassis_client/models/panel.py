from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="Panel")


@_attrs_define
class Panel:
    """The built-in panel: its connector, its EDID id and name.

    Attributes:
        connector (str):
        panel_id (str):
        name (None | str | Unset):
    """

    connector: str
    panel_id: str
    name: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        connector = self.connector

        panel_id = self.panel_id

        name: None | str | Unset
        if isinstance(self.name, Unset):
            name = UNSET
        else:
            name = self.name

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "connector": connector,
                "panel_id": panel_id,
            }
        )
        if name is not UNSET:
            field_dict["name"] = name

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        connector = d.pop("connector")

        panel_id = d.pop("panel_id")

        def _parse_name(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        name = _parse_name(d.pop("name", UNSET))

        panel = cls(
            connector=connector,
            panel_id=panel_id,
            name=name,
        )

        return panel
