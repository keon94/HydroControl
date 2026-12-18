from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

if TYPE_CHECKING:
    from ..models.fan_profile_curves import FanProfileCurves


T = TypeVar("T", bound="FanProfile")


@_attrs_define
class FanProfile:
    """A named set of curves, one per fan; built-in ones can't be changed.

    Attributes:
        name (str):
        builtin (bool):
        curves (FanProfileCurves):
    """

    name: str
    builtin: bool
    curves: FanProfileCurves

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        builtin = self.builtin

        curves = self.curves.to_dict()

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
                "builtin": builtin,
                "curves": curves,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.fan_profile_curves import FanProfileCurves

        d = dict(src_dict)
        name = d.pop("name")

        builtin = d.pop("builtin")

        curves = FanProfileCurves.from_dict(d.pop("curves"))

        fan_profile = cls(
            name=name,
            builtin=builtin,
            curves=curves,
        )

        return fan_profile
