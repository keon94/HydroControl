from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="Effect")


@_attrs_define
class Effect:
    """A keyboard effect; which settings it takes: /api/rgb/effects.

    Attributes:
        name (str | Unset):  Default: 'rainbow'.
        speed (int | Unset):  Default: 5.
        brightness (int | Unset):  Default: 25.
        color_idx (int | Unset):  Default: 8.
        direction_idx (int | Unset):  Default: 1.
        save (bool | Unset):  Default: False.
        reactive (bool | Unset):  Default: False.
    """

    name: str | Unset = "rainbow"
    speed: int | Unset = 5
    brightness: int | Unset = 25
    color_idx: int | Unset = 8
    direction_idx: int | Unset = 1
    save: bool | Unset = False
    reactive: bool | Unset = False

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        speed = self.speed

        brightness = self.brightness

        color_idx = self.color_idx

        direction_idx = self.direction_idx

        save = self.save

        reactive = self.reactive

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if name is not UNSET:
            field_dict["name"] = name
        if speed is not UNSET:
            field_dict["speed"] = speed
        if brightness is not UNSET:
            field_dict["brightness"] = brightness
        if color_idx is not UNSET:
            field_dict["color_idx"] = color_idx
        if direction_idx is not UNSET:
            field_dict["direction_idx"] = direction_idx
        if save is not UNSET:
            field_dict["save"] = save
        if reactive is not UNSET:
            field_dict["reactive"] = reactive

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        name = d.pop("name", UNSET)

        speed = d.pop("speed", UNSET)

        brightness = d.pop("brightness", UNSET)

        color_idx = d.pop("color_idx", UNSET)

        direction_idx = d.pop("direction_idx", UNSET)

        save = d.pop("save", UNSET)

        reactive = d.pop("reactive", UNSET)

        effect = cls(
            name=name,
            speed=speed,
            brightness=brightness,
            color_idx=color_idx,
            direction_idx=direction_idx,
            save=save,
            reactive=reactive,
        )

        return effect
