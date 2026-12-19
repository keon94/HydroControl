from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.per_key_colors import PerKeyColors


T = TypeVar("T", bound="PerKey")


@_attrs_define
class PerKey:
    """Colours by key id ("#RRGGBB"); `correct`: through the keyboard's
    colour correction; `save`: kept by the keyboard.

        Attributes:
            colors (PerKeyColors | Unset):
            brightness (int | None | Unset):
            save (bool | Unset):  Default: False.
            correct (bool | Unset):  Default: False.
    """

    colors: PerKeyColors | Unset = UNSET
    brightness: int | None | Unset = UNSET
    save: bool | Unset = False
    correct: bool | Unset = False

    def to_dict(self) -> dict[str, Any]:
        colors: dict[str, Any] | Unset = UNSET
        if not isinstance(self.colors, Unset):
            colors = self.colors.to_dict()

        brightness: int | None | Unset
        if isinstance(self.brightness, Unset):
            brightness = UNSET
        else:
            brightness = self.brightness

        save = self.save

        correct = self.correct

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if colors is not UNSET:
            field_dict["colors"] = colors
        if brightness is not UNSET:
            field_dict["brightness"] = brightness
        if save is not UNSET:
            field_dict["save"] = save
        if correct is not UNSET:
            field_dict["correct"] = correct

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.per_key_colors import PerKeyColors

        d = dict(src_dict)
        _colors = d.pop("colors", UNSET)
        colors: PerKeyColors | Unset
        if isinstance(_colors, Unset):
            colors = UNSET
        else:
            colors = PerKeyColors.from_dict(_colors)

        def _parse_brightness(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        brightness = _parse_brightness(d.pop("brightness", UNSET))

        save = d.pop("save", UNSET)

        correct = d.pop("correct", UNSET)

        per_key = cls(
            colors=colors,
            brightness=brightness,
            save=save,
            correct=correct,
        )

        return per_key
