from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.fan_curve import FanCurve
    from ..models.pump_curve import PumpCurve


T = TypeVar("T", bound="DockProfileSave")


@_attrs_define
class DockProfileSave:
    """Save `fan` and `pump` (None: the system's) as `name`; `new`: refuse
    if the name is taken.

        Attributes:
            name (str):
            fan (FanCurve | None | Unset):
            pump (None | PumpCurve | Unset):
            new (bool | Unset):  Default: False.
    """

    name: str
    fan: FanCurve | None | Unset = UNSET
    pump: None | PumpCurve | Unset = UNSET
    new: bool | Unset = False

    def to_dict(self) -> dict[str, Any]:
        from ..models.fan_curve import FanCurve
        from ..models.pump_curve import PumpCurve

        name = self.name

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

        new = self.new

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
            }
        )
        if fan is not UNSET:
            field_dict["fan"] = fan
        if pump is not UNSET:
            field_dict["pump"] = pump
        if new is not UNSET:
            field_dict["new"] = new

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.fan_curve import FanCurve
        from ..models.pump_curve import PumpCurve

        d = dict(src_dict)
        name = d.pop("name")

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

        new = d.pop("new", UNSET)

        dock_profile_save = cls(
            name=name,
            fan=fan,
            pump=pump,
            new=new,
        )

        return dock_profile_save
