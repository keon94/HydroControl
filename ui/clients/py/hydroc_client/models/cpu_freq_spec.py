from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="CpuFreqSpec")


@_attrs_define
class CpuFreqSpec:
    """
    Attributes:
        min_mhz (int):
        max_mhz (int):
    """

    min_mhz: int
    max_mhz: int

    def to_dict(self) -> dict[str, Any]:
        min_mhz = self.min_mhz

        max_mhz = self.max_mhz

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "min_mhz": min_mhz,
                "max_mhz": max_mhz,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        min_mhz = d.pop("min_mhz")

        max_mhz = d.pop("max_mhz")

        cpu_freq_spec = cls(
            min_mhz=min_mhz,
            max_mhz=max_mhz,
        )

        return cpu_freq_spec
