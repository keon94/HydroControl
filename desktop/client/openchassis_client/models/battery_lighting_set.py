from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.lighting_run import LightingRun
    from ..models.watcher import Watcher


T = TypeVar("T", bound="BatteryLightingSet")


@_attrs_define
class BatteryLightingSet:
    """
    Attributes:
        mode (str):
        modes (list[str]):
        watcher (Watcher): What follows the power source, with the events hub under it.
        ok (bool):
        on_battery (bool | None | Unset):
        applied (None | str | Unset):
        keyboard_saved (int | None | Unset):
        error (None | str | Unset):
        result (LightingRun | None | Unset):
    """

    mode: str
    modes: list[str]
    watcher: Watcher
    ok: bool
    on_battery: bool | None | Unset = UNSET
    applied: None | str | Unset = UNSET
    keyboard_saved: int | None | Unset = UNSET
    error: None | str | Unset = UNSET
    result: LightingRun | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.lighting_run import LightingRun

        mode = self.mode

        modes = self.modes

        watcher = self.watcher.to_dict()

        ok = self.ok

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

        error: None | str | Unset
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        result: dict[str, Any] | None | Unset
        if isinstance(self.result, Unset):
            result = UNSET
        elif isinstance(self.result, LightingRun):
            result = self.result.to_dict()
        else:
            result = self.result

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "mode": mode,
                "modes": modes,
                "watcher": watcher,
                "ok": ok,
            }
        )
        if on_battery is not UNSET:
            field_dict["on_battery"] = on_battery
        if applied is not UNSET:
            field_dict["applied"] = applied
        if keyboard_saved is not UNSET:
            field_dict["keyboard_saved"] = keyboard_saved
        if error is not UNSET:
            field_dict["error"] = error
        if result is not UNSET:
            field_dict["result"] = result

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.lighting_run import LightingRun
        from ..models.watcher import Watcher

        d = dict(src_dict)
        mode = d.pop("mode")

        modes = cast(list[str], d.pop("modes"))

        watcher = Watcher.from_dict(d.pop("watcher"))

        ok = d.pop("ok")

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

        def _parse_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error = _parse_error(d.pop("error", UNSET))

        def _parse_result(data: object) -> LightingRun | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                result_type_0 = LightingRun.from_dict(data)

                return result_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(LightingRun | None | Unset, data)

        result = _parse_result(d.pop("result", UNSET))

        battery_lighting_set = cls(
            mode=mode,
            modes=modes,
            watcher=watcher,
            ok=ok,
            on_battery=on_battery,
            applied=applied,
            keyboard_saved=keyboard_saved,
            error=error,
            result=result,
        )

        return battery_lighting_set
