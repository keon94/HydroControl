from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.watcher import Watcher


T = TypeVar("T", bound="BatteryLighting")


@_attrs_define
class BatteryLighting:
    """The setting and its choices, whether on battery (None: unknown), the
    watcher, the mode in force and the keyboard level kept to put back.

        Attributes:
            mode (str):
            modes (list[str]):
            watcher (Watcher): What follows the power source, with the events hub under it.
            on_battery (bool | None | Unset):
            applied (None | str | Unset):
            keyboard_saved (int | None | Unset):
    """

    mode: str
    modes: list[str]
    watcher: Watcher
    on_battery: bool | None | Unset = UNSET
    applied: None | str | Unset = UNSET
    keyboard_saved: int | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        mode = self.mode

        modes = self.modes

        watcher = self.watcher.to_dict()

        on_battery: bool | None | Unset
        if isinstance(self.on_battery, Unset):
            on_battery = UNSET
        else:
            on_battery = self.on_battery

        applied: None | str | Unset
        if isinstance(self.applied, Unset):
            applied = UNSET
        else:
            applied = self.applied

        keyboard_saved: int | None | Unset
        if isinstance(self.keyboard_saved, Unset):
            keyboard_saved = UNSET
        else:
            keyboard_saved = self.keyboard_saved

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "mode": mode,
                "modes": modes,
                "watcher": watcher,
            }
        )
        if on_battery is not UNSET:
            field_dict["on_battery"] = on_battery
        if applied is not UNSET:
            field_dict["applied"] = applied
        if keyboard_saved is not UNSET:
            field_dict["keyboard_saved"] = keyboard_saved

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.watcher import Watcher

        d = dict(src_dict)
        mode = d.pop("mode")

        modes = cast(list[str], d.pop("modes"))

        watcher = Watcher.from_dict(d.pop("watcher"))

        def _parse_on_battery(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        on_battery = _parse_on_battery(d.pop("on_battery", UNSET))

        def _parse_applied(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        applied = _parse_applied(d.pop("applied", UNSET))

        def _parse_keyboard_saved(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        keyboard_saved = _parse_keyboard_saved(d.pop("keyboard_saved", UNSET))

        battery_lighting = cls(
            mode=mode,
            modes=modes,
            watcher=watcher,
            on_battery=on_battery,
            applied=applied,
            keyboard_saved=keyboard_saved,
        )

        return battery_lighting
