from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

from ..models.preset_choice_via import PresetChoiceVia
from ..types import UNSET, Unset

T = TypeVar("T", bound="PresetChoice")


@_attrs_define
class PresetChoice:
    """
    Attributes:
        preset (str):
        via (PresetChoiceVia | Unset):  Default: PresetChoiceVia.APP.
    """

    preset: str
    via: PresetChoiceVia | Unset = PresetChoiceVia.APP

    def to_dict(self) -> dict[str, Any]:
        preset = self.preset

        via: str | Unset = UNSET
        if not isinstance(self.via, Unset):
            via = self.via.value

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "preset": preset,
            }
        )
        if via is not UNSET:
            field_dict["via"] = via

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        preset = d.pop("preset")

        _via = d.pop("via", UNSET)
        via: PresetChoiceVia | Unset
        if isinstance(_via, Unset):
            via = UNSET
        else:
            via = PresetChoiceVia(_via)

        preset_choice = cls(
            preset=preset,
            via=via,
        )

        return preset_choice
