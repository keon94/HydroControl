from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.button import Button
    from ..models.coolings import Coolings
    from ..models.current import Current
    from ..models.native_mode import NativeMode
    from ..models.on_power import OnPower
    from ..models.preset_info import PresetInfo
    from ..models.preset_listing_tools import PresetListingTools


T = TypeVar("T", bound="PresetListing")


@_attrs_define
class PresetListing:
    """GET /api/presets: with the coolings, what's in force, the tools
    each part (cpu, gpu) can run, the machine's own modes and the one in
    force, the power source, and the profile button.

        Attributes:
            presets (list[PresetInfo]):
            on_power (OnPower): The preset put in force on each power source; None for none.
            cooling (Coolings): The cooling in force and those the machine can be in.
            current (Current): What's in force, as a preset: the base a new one starts from.
            tools (PresetListingTools):
            native (list[NativeMode]):
            button (Button): The machine's profile button: whether it's heard, and how often pressed.
            applied (None | str | Unset):
            native_active (None | str | Unset):
            power_now (None | str | Unset):
    """

    presets: list[PresetInfo]
    on_power: OnPower
    cooling: Coolings
    current: Current
    tools: PresetListingTools
    native: list[NativeMode]
    button: Button
    applied: None | str | Unset = UNSET
    native_active: None | str | Unset = UNSET
    power_now: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        presets = []
        for presets_item_data in self.presets:
            presets_item = presets_item_data.to_dict()
            presets.append(presets_item)

        on_power = self.on_power.to_dict()

        cooling = self.cooling.to_dict()

        current = self.current.to_dict()

        tools = self.tools.to_dict()

        native = []
        for native_item_data in self.native:
            native_item = native_item_data.to_dict()
            native.append(native_item)

        button = self.button.to_dict()

        applied: None | str | Unset
        if isinstance(self.applied, Unset):
            applied = UNSET
        else:
            applied = self.applied

        native_active: None | str | Unset
        if isinstance(self.native_active, Unset):
            native_active = UNSET
        else:
            native_active = self.native_active

        power_now: None | str | Unset
        if isinstance(self.power_now, Unset):
            power_now = UNSET
        else:
            power_now = self.power_now

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "presets": presets,
                "on_power": on_power,
                "cooling": cooling,
                "current": current,
                "tools": tools,
                "native": native,
                "button": button,
            }
        )
        if applied is not UNSET:
            field_dict["applied"] = applied
        if native_active is not UNSET:
            field_dict["native_active"] = native_active
        if power_now is not UNSET:
            field_dict["power_now"] = power_now

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.button import Button
        from ..models.coolings import Coolings
        from ..models.current import Current
        from ..models.native_mode import NativeMode
        from ..models.on_power import OnPower
        from ..models.preset_info import PresetInfo
        from ..models.preset_listing_tools import PresetListingTools

        d = dict(src_dict)
        presets = []
        _presets = d.pop("presets")
        for presets_item_data in _presets:
            presets_item = PresetInfo.from_dict(presets_item_data)

            presets.append(presets_item)

        on_power = OnPower.from_dict(d.pop("on_power"))

        cooling = Coolings.from_dict(d.pop("cooling"))

        current = Current.from_dict(d.pop("current"))

        tools = PresetListingTools.from_dict(d.pop("tools"))

        native = []
        _native = d.pop("native")
        for native_item_data in _native:
            native_item = NativeMode.from_dict(native_item_data)

            native.append(native_item)

        button = Button.from_dict(d.pop("button"))

        def _parse_applied(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        applied = _parse_applied(d.pop("applied", UNSET))

        def _parse_native_active(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        native_active = _parse_native_active(d.pop("native_active", UNSET))

        def _parse_power_now(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        power_now = _parse_power_now(d.pop("power_now", UNSET))

        preset_listing = cls(
            presets=presets,
            on_power=on_power,
            cooling=cooling,
            current=current,
            tools=tools,
            native=native,
            button=button,
            applied=applied,
            native_active=native_active,
            power_now=power_now,
        )

        return preset_listing
