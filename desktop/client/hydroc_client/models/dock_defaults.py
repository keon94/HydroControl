from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

if TYPE_CHECKING:
    from ..models.fan_curve import FanCurve
    from ..models.pump_curve import PumpCurve


T = TypeVar("T", bound="DockDefaults")


@_attrs_define
class DockDefaults:
    """What the dock runs at with no curve of ours, and the curves offered
    to start from.

        Attributes:
            fan (int):
            pump (str):
            fan_curve (FanCurve): Steps by temperature, rising; it steps down `hysteresis_c` below.
            pump_curve (PumpCurve):
    """

    fan: int
    pump: str
    fan_curve: FanCurve
    pump_curve: PumpCurve

    def to_dict(self) -> dict[str, Any]:
        fan = self.fan

        pump = self.pump

        fan_curve = self.fan_curve.to_dict()

        pump_curve = self.pump_curve.to_dict()

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "fan": fan,
                "pump": pump,
                "fan_curve": fan_curve,
                "pump_curve": pump_curve,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.fan_curve import FanCurve
        from ..models.pump_curve import PumpCurve

        d = dict(src_dict)
        fan = d.pop("fan")

        pump = d.pop("pump")

        fan_curve = FanCurve.from_dict(d.pop("fan_curve"))

        pump_curve = PumpCurve.from_dict(d.pop("pump_curve"))

        dock_defaults = cls(
            fan=fan,
            pump=pump,
            fan_curve=fan_curve,
            pump_curve=pump_curve,
        )

        return dock_defaults
