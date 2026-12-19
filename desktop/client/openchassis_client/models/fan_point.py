from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="FanPoint")


@_attrs_define
class FanPoint:
    """The fan at `duty` percent from `up_c` up, until it falls below
    `down_c`.

        Attributes:
            up_c (int):
            down_c (int):
            duty (int):
    """

    up_c: int
    down_c: int
    duty: int

    def to_dict(self) -> dict[str, Any]:
        up_c = self.up_c

        down_c = self.down_c

        duty = self.duty

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "up_c": up_c,
                "down_c": down_c,
                "duty": duty,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        up_c = d.pop("up_c")

        down_c = d.pop("down_c")

        duty = d.pop("duty")

        fan_point = cls(
            up_c=up_c,
            down_c=down_c,
            duty=duty,
        )

        return fan_point
