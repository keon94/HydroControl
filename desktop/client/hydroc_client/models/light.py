from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="Light")


@_attrs_define
class Light:
    """The dock's light: "system", "off" or one of its effects, with
    `color` (#RRGGBB) for an effect.

        Attributes:
            effect (str):
            color (None | str | Unset):
    """

    effect: str
    color: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        effect = self.effect

        color: None | str | Unset
        if isinstance(self.color, Unset):
            color = UNSET
        else:
            color = self.color

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "effect": effect,
            }
        )
        if color is not UNSET:
            field_dict["color"] = color

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        effect = d.pop("effect")

        def _parse_color(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        color = _parse_color(d.pop("color", UNSET))

        light = cls(
            effect=effect,
            color=color,
        )

        return light
