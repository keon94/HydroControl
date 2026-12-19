from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="Lightbar")


@_attrs_define
class Lightbar:
    """
    Attributes:
        mode (str | Unset):  Default: 'static'.
        color (str | Unset):  Default: '#8CBF73'.
        brightness (int | Unset):  Default: 100.
        speed (int | Unset):  Default: 5.
    """

    mode: str | Unset = "static"
    color: str | Unset = "#8CBF73"
    brightness: int | Unset = 100
    speed: int | Unset = 5

    def to_dict(self) -> dict[str, Any]:
        mode = self.mode

        color = self.color

        brightness = self.brightness

        speed = self.speed

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if mode is not UNSET:
            field_dict["mode"] = mode
        if color is not UNSET:
            field_dict["color"] = color
        if brightness is not UNSET:
            field_dict["brightness"] = brightness
        if speed is not UNSET:
            field_dict["speed"] = speed

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        mode = d.pop("mode", UNSET)

        color = d.pop("color", UNSET)

        brightness = d.pop("brightness", UNSET)

        speed = d.pop("speed", UNSET)

        lightbar = cls(
            mode=mode,
            color=color,
            brightness=brightness,
            speed=speed,
        )

        return lightbar
