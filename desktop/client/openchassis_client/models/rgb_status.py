from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="RgbStatus")


@_attrs_define
class RgbStatus:
    """Whether each light is there; why not, or what drives it.

    Attributes:
        keyboard (bool):
        keyboard_error (str):
        lightbar (bool):
        lightbar_error (str):
    """

    keyboard: bool
    keyboard_error: str
    lightbar: bool
    lightbar_error: str

    def to_dict(self) -> dict[str, Any]:
        keyboard = self.keyboard

        keyboard_error = self.keyboard_error

        lightbar = self.lightbar

        lightbar_error = self.lightbar_error

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "keyboard": keyboard,
                "keyboard_error": keyboard_error,
                "lightbar": lightbar,
                "lightbar_error": lightbar_error,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        keyboard = d.pop("keyboard")

        keyboard_error = d.pop("keyboard_error")

        lightbar = d.pop("lightbar")

        lightbar_error = d.pop("lightbar_error")

        rgb_status = cls(
            keyboard=keyboard,
            keyboard_error=keyboard_error,
            lightbar=lightbar,
            lightbar_error=lightbar_error,
        )

        return rgb_status
