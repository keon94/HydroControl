from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="LightEffect")


@_attrs_define
class LightEffect:
    """An effect the dock's light runs; `own_colors`: the colour is ignored.

    Attributes:
        name (str):
        label (str):
        own_colors (bool):
    """

    name: str
    label: str
    own_colors: bool

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        label = self.label

        own_colors = self.own_colors

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
                "label": label,
                "own_colors": own_colors,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        name = d.pop("name")

        label = d.pop("label")

        own_colors = d.pop("own_colors")

        light_effect = cls(
            name=name,
            label=label,
            own_colors=own_colors,
        )

        return light_effect
