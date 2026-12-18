from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="OnPower")


@_attrs_define
class OnPower:
    """The preset put in force on each power source; None for none.

    Attributes:
        ac (None | str | Unset):
        usbc (None | str | Unset):
        battery (None | str | Unset):
    """

    ac: None | str | Unset = UNSET
    usbc: None | str | Unset = UNSET
    battery: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        ac: None | str | Unset
        if isinstance(self.ac, Unset):
            ac = UNSET
        else:
            ac = self.ac

        usbc: None | str | Unset
        if isinstance(self.usbc, Unset):
            usbc = UNSET
        else:
            usbc = self.usbc

        battery: None | str | Unset
        if isinstance(self.battery, Unset):
            battery = UNSET
        else:
            battery = self.battery

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if ac is not UNSET:
            field_dict["ac"] = ac
        if usbc is not UNSET:
            field_dict["usbc"] = usbc
        if battery is not UNSET:
            field_dict["battery"] = battery

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)

        def _parse_ac(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        ac = _parse_ac(d.pop("ac", UNSET))

        def _parse_usbc(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        usbc = _parse_usbc(d.pop("usbc", UNSET))

        def _parse_battery(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        battery = _parse_battery(d.pop("battery", UNSET))

        on_power = cls(
            ac=ac,
            usbc=usbc,
            battery=battery,
        )

        return on_power
