from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="FanProfileRename")


@_attrs_define
class FanProfileRename:
    """
    Attributes:
        name (str):
        to (str):
        cooling (None | str | Unset):
    """

    name: str
    to: str
    cooling: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        to = self.to

        cooling: None | str | Unset
        if isinstance(self.cooling, Unset):
            cooling = UNSET
        else:
            cooling = self.cooling

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
                "to": to,
            }
        )
        if cooling is not UNSET:
            field_dict["cooling"] = cooling

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        name = d.pop("name")

        to = d.pop("to")

        def _parse_cooling(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        cooling = _parse_cooling(d.pop("cooling", UNSET))

        fan_profile_rename = cls(
            name=name,
            to=to,
            cooling=cooling,
        )

        return fan_profile_rename
