from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.fan_curve import FanCurve
    from ..models.pump_curve import PumpCurve


T = TypeVar("T", bound="DockProfile")


@_attrs_define
class DockProfile:
    """A fan and a pump curve under a name; None: the system's.

    Attributes:
        name (str):
        builtin (bool):
        fan (FanCurve | None | Unset):
        pump (None | PumpCurve | Unset):
    """

    name: str
    builtin: bool
    fan: FanCurve | None | Unset = UNSET
    pump: None | PumpCurve | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.fan_curve import FanCurve
        from ..models.pump_curve import PumpCurve

        name = self.name

        builtin = self.builtin

        fan: dict[str, Any] | None | Unset
        if isinstance(self.fan, Unset):
            fan = UNSET
        elif isinstance(self.fan, FanCurve):
            fan = self.fan.to_dict()
        else:
            fan = self.fan

        pump: dict[str, Any] | None | Unset
        if isinstance(self.pump, Unset):
            pump = UNSET
        elif isinstance(self.pump, PumpCurve):
            pump = self.pump.to_dict()
        else:
            pump = self.pump

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
                "builtin": builtin,
            }
        )
        if fan is not UNSET:
            field_dict["fan"] = fan
        if pump is not UNSET:
            field_dict["pump"] = pump

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.fan_curve import FanCurve
        from ..models.pump_curve import PumpCurve

        d = dict(src_dict)
        name = d.pop("name")

        builtin = d.pop("builtin")

        def _parse_fan(data: object) -> FanCurve | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                fan_type_0 = FanCurve.from_dict(data)

                return fan_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(FanCurve | None | Unset, data)

        fan = _parse_fan(d.pop("fan", UNSET))

        def _parse_pump(data: object) -> None | PumpCurve | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                pump_type_0 = PumpCurve.from_dict(data)

                return pump_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | PumpCurve | Unset, data)

        pump = _parse_pump(d.pop("pump", UNSET))

        dock_profile = cls(
            name=name,
            builtin=builtin,
            fan=fan,
            pump=pump,
        )

        return dock_profile
