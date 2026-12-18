from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.dock_profile import DockProfile
    from ..models.range_ import Range


T = TypeVar("T", bound="DockEdited")


@_attrs_define
class DockEdited:
    """After a change: the profile's name after it and, when it was the
    one in force, whether the dock took it (`live`).

        Attributes:
            supported (bool):
            profiles (list[DockProfile]):
            ok (bool):
            name (str):
            in_force (None | str | Unset):
            fan_range (None | Range | Unset):
            pump_modes (list[str] | None | Unset):
            pump_off (None | str | Unset):
            live (bool | None | Unset):
    """

    supported: bool
    profiles: list[DockProfile]
    ok: bool
    name: str
    in_force: None | str | Unset = UNSET
    fan_range: None | Range | Unset = UNSET
    pump_modes: list[str] | None | Unset = UNSET
    pump_off: None | str | Unset = UNSET
    live: bool | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.range_ import Range

        supported = self.supported

        profiles = []
        for profiles_item_data in self.profiles:
            profiles_item = profiles_item_data.to_dict()
            profiles.append(profiles_item)

        ok = self.ok

        name = self.name

        in_force: None | str | Unset
        if isinstance(self.in_force, Unset):
            in_force = UNSET
        else:
            in_force = self.in_force

        fan_range: dict[str, Any] | None | Unset
        if isinstance(self.fan_range, Unset):
            fan_range = UNSET
        elif isinstance(self.fan_range, Range):
            fan_range = self.fan_range.to_dict()
        else:
            fan_range = self.fan_range

        pump_modes: list[str] | None | Unset
        if isinstance(self.pump_modes, Unset):
            pump_modes = UNSET
        elif isinstance(self.pump_modes, list):
            pump_modes = self.pump_modes

        else:
            pump_modes = self.pump_modes

        pump_off: None | str | Unset
        if isinstance(self.pump_off, Unset):
            pump_off = UNSET
        else:
            pump_off = self.pump_off

        live: bool | None | Unset
        if isinstance(self.live, Unset):
            live = UNSET
        else:
            live = self.live

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "supported": supported,
                "profiles": profiles,
                "ok": ok,
                "name": name,
            }
        )
        if in_force is not UNSET:
            field_dict["in_force"] = in_force
        if fan_range is not UNSET:
            field_dict["fan_range"] = fan_range
        if pump_modes is not UNSET:
            field_dict["pump_modes"] = pump_modes
        if pump_off is not UNSET:
            field_dict["pump_off"] = pump_off
        if live is not UNSET:
            field_dict["live"] = live

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.dock_profile import DockProfile
        from ..models.range_ import Range

        d = dict(src_dict)
        supported = d.pop("supported")

        profiles = []
        _profiles = d.pop("profiles")
        for profiles_item_data in _profiles:
            profiles_item = DockProfile.from_dict(profiles_item_data)

            profiles.append(profiles_item)

        ok = d.pop("ok")

        name = d.pop("name")

        def _parse_in_force(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        in_force = _parse_in_force(d.pop("in_force", UNSET))

        def _parse_fan_range(data: object) -> None | Range | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                fan_range_type_0 = Range.from_dict(data)

                return fan_range_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | Range | Unset, data)

        fan_range = _parse_fan_range(d.pop("fan_range", UNSET))

        def _parse_pump_modes(data: object) -> list[str] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                pump_modes_type_0 = cast(list[str], data)

                return pump_modes_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[str] | None | Unset, data)

        pump_modes = _parse_pump_modes(d.pop("pump_modes", UNSET))

        def _parse_pump_off(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        pump_off = _parse_pump_off(d.pop("pump_off", UNSET))

        def _parse_live(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        live = _parse_live(d.pop("live", UNSET))

        dock_edited = cls(
            supported=supported,
            profiles=profiles,
            ok=ok,
            name=name,
            in_force=in_force,
            fan_range=fan_range,
            pump_modes=pump_modes,
            pump_off=pump_off,
            live=live,
        )

        return dock_edited
