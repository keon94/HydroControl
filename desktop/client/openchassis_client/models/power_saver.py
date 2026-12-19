from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.rtx import Rtx
    from ..models.saver_run import SaverRun
    from ..models.watcher import Watcher


T = TypeVar("T", bound="PowerSaver")


@_attrs_define
class PowerSaver:
    """The setting and its choices, whether it's wanted and engaged, what
    it changed (brightness capped, the power profile it replaced), its last
    run, the panel's refresh rate and its targets, the watcher and the GPU.

        Attributes:
            mode (str):
            modes (list[str]):
            wanted (bool):
            active (bool):
            brightness_capped (bool):
            panel_hz_target (int):
            brightness_cap_pct (int):
            watcher (Watcher): What follows the power source, with the events hub under it.
            rtx (Rtx): The discrete GPU: its runtime PM state, how long awake and, while
                it is, why: whether the driver lets it sleep (runtime_d3), the displays
                lit on it, and the processes holding it open.
            on_battery (bool | None | Unset):
            ppd_changed (None | str | Unset):
            last (None | SaverRun | Unset):
            panel_hz (float | None | Unset):
    """

    mode: str
    modes: list[str]
    wanted: bool
    active: bool
    brightness_capped: bool
    panel_hz_target: int
    brightness_cap_pct: int
    watcher: Watcher
    rtx: Rtx
    on_battery: bool | None | Unset = UNSET
    ppd_changed: None | str | Unset = UNSET
    last: None | SaverRun | Unset = UNSET
    panel_hz: float | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.saver_run import SaverRun

        mode = self.mode

        modes = self.modes

        wanted = self.wanted

        active = self.active

        brightness_capped = self.brightness_capped

        panel_hz_target = self.panel_hz_target

        brightness_cap_pct = self.brightness_cap_pct

        watcher = self.watcher.to_dict()

        rtx = self.rtx.to_dict()

        on_battery: bool | None | Unset
        if isinstance(self.on_battery, Unset):
            on_battery = UNSET
        else:
            on_battery = self.on_battery

        ppd_changed: None | str | Unset
        if isinstance(self.ppd_changed, Unset):
            ppd_changed = UNSET
        else:
            ppd_changed = self.ppd_changed

        last: dict[str, Any] | None | Unset
        if isinstance(self.last, Unset):
            last = UNSET
        elif isinstance(self.last, SaverRun):
            last = self.last.to_dict()
        else:
            last = self.last

        panel_hz: float | None | Unset
        if isinstance(self.panel_hz, Unset):
            panel_hz = UNSET
        else:
            panel_hz = self.panel_hz

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "mode": mode,
                "modes": modes,
                "wanted": wanted,
                "active": active,
                "brightness_capped": brightness_capped,
                "panel_hz_target": panel_hz_target,
                "brightness_cap_pct": brightness_cap_pct,
                "watcher": watcher,
                "rtx": rtx,
            }
        )
        if on_battery is not UNSET:
            field_dict["on_battery"] = on_battery
        if ppd_changed is not UNSET:
            field_dict["ppd_changed"] = ppd_changed
        if last is not UNSET:
            field_dict["last"] = last
        if panel_hz is not UNSET:
            field_dict["panel_hz"] = panel_hz

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.rtx import Rtx
        from ..models.saver_run import SaverRun
        from ..models.watcher import Watcher

        d = dict(src_dict)
        mode = d.pop("mode")

        modes = cast(list[str], d.pop("modes"))

        wanted = d.pop("wanted")

        active = d.pop("active")

        brightness_capped = d.pop("brightness_capped")

        panel_hz_target = d.pop("panel_hz_target")

        brightness_cap_pct = d.pop("brightness_cap_pct")

        watcher = Watcher.from_dict(d.pop("watcher"))

        rtx = Rtx.from_dict(d.pop("rtx"))

        def _parse_on_battery(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        on_battery = _parse_on_battery(d.pop("on_battery", UNSET))

        def _parse_ppd_changed(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        ppd_changed = _parse_ppd_changed(d.pop("ppd_changed", UNSET))

        def _parse_last(data: object) -> None | SaverRun | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                last_type_0 = SaverRun.from_dict(data)

                return last_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | SaverRun | Unset, data)

        last = _parse_last(d.pop("last", UNSET))

        def _parse_panel_hz(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        panel_hz = _parse_panel_hz(d.pop("panel_hz", UNSET))

        power_saver = cls(
            mode=mode,
            modes=modes,
            wanted=wanted,
            active=active,
            brightness_capped=brightness_capped,
            panel_hz_target=panel_hz_target,
            brightness_cap_pct=brightness_cap_pct,
            watcher=watcher,
            rtx=rtx,
            on_battery=on_battery,
            ppd_changed=ppd_changed,
            last=last,
            panel_hz=panel_hz,
        )

        return power_saver
