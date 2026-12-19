from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="NativeChoice")


@_attrs_define
class NativeChoice:
    """Hand the machine to the EC in `mode`; `boost`, if given, with it.

    Attributes:
        mode (str):
        boost (bool | None | Unset):
    """

    mode: str
    boost: bool | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        mode = self.mode

        boost: bool | None | Unset
        if isinstance(self.boost, Unset):
            boost = UNSET
        else:
            boost = self.boost

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "mode": mode,
            }
        )
        if boost is not UNSET:
            field_dict["boost"] = boost

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        mode = d.pop("mode")

        def _parse_boost(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        boost = _parse_boost(d.pop("boost", UNSET))

        native_choice = cls(
            mode=mode,
            boost=boost,
        )

        return native_choice
