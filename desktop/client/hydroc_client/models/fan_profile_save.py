from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.fan_profile_save_curves import FanProfileSaveCurves


T = TypeVar("T", bound="FanProfileSave")


@_attrs_define
class FanProfileSave:
    """Save `curves` as `name`, in `cooling` (else the one in force);
    `new`: refuse if the name is taken.

        Attributes:
            name (str):
            curves (FanProfileSaveCurves):
            cooling (None | str | Unset):
            new (bool | Unset):  Default: False.
    """

    name: str
    curves: FanProfileSaveCurves
    cooling: None | str | Unset = UNSET
    new: bool | Unset = False

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        curves = self.curves.to_dict()

        cooling: None | str | Unset
        if isinstance(self.cooling, Unset):
            cooling = UNSET
        else:
            cooling = self.cooling

        new = self.new

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
                "curves": curves,
            }
        )
        if cooling is not UNSET:
            field_dict["cooling"] = cooling
        if new is not UNSET:
            field_dict["new"] = new

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.fan_profile_save_curves import FanProfileSaveCurves

        d = dict(src_dict)
        name = d.pop("name")

        curves = FanProfileSaveCurves.from_dict(d.pop("curves"))

        def _parse_cooling(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        cooling = _parse_cooling(d.pop("cooling", UNSET))

        new = d.pop("new", UNSET)

        fan_profile_save = cls(
            name=name,
            curves=curves,
            cooling=cooling,
            new=new,
        )

        return fan_profile_save
