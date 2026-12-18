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
        chinbar (bool):
        chinbar_error (str):
    """

    keyboard: bool
    keyboard_error: str
    chinbar: bool
    chinbar_error: str

    def to_dict(self) -> dict[str, Any]:
        keyboard = self.keyboard

        keyboard_error = self.keyboard_error

        chinbar = self.chinbar

        chinbar_error = self.chinbar_error

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "keyboard": keyboard,
                "keyboard_error": keyboard_error,
                "chinbar": chinbar,
                "chinbar_error": chinbar_error,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        keyboard = d.pop("keyboard")

        keyboard_error = d.pop("keyboard_error")

        chinbar = d.pop("chinbar")

        chinbar_error = d.pop("chinbar_error")

        rgb_status = cls(
            keyboard=keyboard,
            keyboard_error=keyboard_error,
            chinbar=chinbar,
            chinbar_error=chinbar_error,
        )

        return rgb_status
