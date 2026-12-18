from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

if TYPE_CHECKING:
    from ..models.pump_step import PumpStep


T = TypeVar("T", bound="PumpCurve")


@_attrs_define
class PumpCurve:
    """
    Attributes:
        points (list[PumpStep]):
        hysteresis_c (int):
    """

    points: list[PumpStep]
    hysteresis_c: int

    def to_dict(self) -> dict[str, Any]:
        points = []
        for points_item_data in self.points:
            points_item = points_item_data.to_dict()
            points.append(points_item)

        hysteresis_c = self.hysteresis_c

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "points": points,
                "hysteresis_c": hysteresis_c,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.pump_step import PumpStep

        d = dict(src_dict)
        points = []
        _points = d.pop("points")
        for points_item_data in _points:
            points_item = PumpStep.from_dict(points_item_data)

            points.append(points_item)

        hysteresis_c = d.pop("hysteresis_c")

        pump_curve = cls(
            points=points,
            hysteresis_c=hysteresis_c,
        )

        return pump_curve
