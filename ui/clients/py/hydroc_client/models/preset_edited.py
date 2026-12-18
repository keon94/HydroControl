from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.on_power import OnPower
    from ..models.preset_info import PresetInfo


T = TypeVar("T", bound="PresetEdited")


@_attrs_define
class PresetEdited:
    """
    Attributes:
        presets (list[PresetInfo]):
        on_power (OnPower): The preset put in force on each power source; None for none.
        ok (bool):
        applied (None | str | Unset):
        id (None | str | Unset):
    """

    presets: list[PresetInfo]
    on_power: OnPower
    ok: bool
    applied: None | str | Unset = UNSET
    id: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        presets = []
        for presets_item_data in self.presets:
            presets_item = presets_item_data.to_dict()
            presets.append(presets_item)

        on_power = self.on_power.to_dict()

        ok = self.ok

        applied: None | str | Unset
        if isinstance(self.applied, Unset):
            applied = UNSET
        else:
            applied = self.applied

        id: None | str | Unset
        if isinstance(self.id, Unset):
            id = UNSET
        else:
            id = self.id

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "presets": presets,
                "on_power": on_power,
                "ok": ok,
            }
        )
        if applied is not UNSET:
            field_dict["applied"] = applied
        if id is not UNSET:
            field_dict["id"] = id

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.on_power import OnPower
        from ..models.preset_info import PresetInfo

        d = dict(src_dict)
        presets = []
        _presets = d.pop("presets")
        for presets_item_data in _presets:
            presets_item = PresetInfo.from_dict(presets_item_data)

            presets.append(presets_item)

        on_power = OnPower.from_dict(d.pop("on_power"))

        ok = d.pop("ok")

        def _parse_applied(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        applied = _parse_applied(d.pop("applied", UNSET))

        def _parse_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        id = _parse_id(d.pop("id", UNSET))

        preset_edited = cls(
            presets=presets,
            on_power=on_power,
            ok=ok,
            applied=applied,
            id=id,
        )

        return preset_edited
