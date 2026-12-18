from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="CurveLimits")


@_attrs_define
class CurveLimits:
    """
    Attributes:
        temp_min_c (int):
        temp_max_c (int):
        max_points (int):
        hysteresis_max_c (int):
        pump_off_max_c (int):
    """

    temp_min_c: int
    temp_max_c: int
    max_points: int
    hysteresis_max_c: int
    pump_off_max_c: int

    def to_dict(self) -> dict[str, Any]:
        temp_min_c = self.temp_min_c

        temp_max_c = self.temp_max_c

        max_points = self.max_points

        hysteresis_max_c = self.hysteresis_max_c

        pump_off_max_c = self.pump_off_max_c

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "temp_min_c": temp_min_c,
                "temp_max_c": temp_max_c,
                "max_points": max_points,
                "hysteresis_max_c": hysteresis_max_c,
                "pump_off_max_c": pump_off_max_c,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        temp_min_c = d.pop("temp_min_c")

        temp_max_c = d.pop("temp_max_c")

        max_points = d.pop("max_points")

        hysteresis_max_c = d.pop("hysteresis_max_c")

        pump_off_max_c = d.pop("pump_off_max_c")

        curve_limits = cls(
            temp_min_c=temp_min_c,
            temp_max_c=temp_max_c,
            max_points=max_points,
            hysteresis_max_c=hysteresis_max_c,
            pump_off_max_c=pump_off_max_c,
        )

        return curve_limits
