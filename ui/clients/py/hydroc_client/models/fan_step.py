from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="FanStep")


@_attrs_define
class FanStep:
    """The dock's fan at `duty` percent from `temp_c` up.

    Attributes:
        temp_c (int):
        duty (int):
    """

    temp_c: int
    duty: int

    def to_dict(self) -> dict[str, Any]:
        temp_c = self.temp_c

        duty = self.duty

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "temp_c": temp_c,
                "duty": duty,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        temp_c = d.pop("temp_c")

        duty = d.pop("duty")

        fan_step = cls(
            temp_c=temp_c,
            duty=duty,
        )

        return fan_step
