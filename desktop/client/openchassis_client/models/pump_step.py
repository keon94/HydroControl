from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="PumpStep")


@_attrs_define
class PumpStep:
    """The dock's pump at `mode` (one of its pump_modes) from `temp_c` up.

    Attributes:
        temp_c (int):
        mode (str):
    """

    temp_c: int
    mode: str

    def to_dict(self) -> dict[str, Any]:
        temp_c = self.temp_c

        mode = self.mode

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "temp_c": temp_c,
                "mode": mode,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        temp_c = d.pop("temp_c")

        mode = d.pop("mode")

        pump_step = cls(
            temp_c=temp_c,
            mode=mode,
        )

        return pump_step
