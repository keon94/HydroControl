from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.power_limit import PowerLimit


T = TypeVar("T", bound="CpuPowerSpec")


@_attrs_define
class CpuPowerSpec:
    """
    Attributes:
        limits (list[PowerLimit]):
        readable (bool):
        note (str | Unset):  Default: ''.
    """

    limits: list[PowerLimit]
    readable: bool
    note: str | Unset = ""

    def to_dict(self) -> dict[str, Any]:
        limits = []
        for limits_item_data in self.limits:
            limits_item = limits_item_data.to_dict()
            limits.append(limits_item)

        readable = self.readable

        note = self.note

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "limits": limits,
                "readable": readable,
            }
        )
        if note is not UNSET:
            field_dict["note"] = note

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.power_limit import PowerLimit

        d = dict(src_dict)
        limits = []
        _limits = d.pop("limits")
        for limits_item_data in _limits:
            limits_item = PowerLimit.from_dict(limits_item_data)

            limits.append(limits_item)

        readable = d.pop("readable")

        note = d.pop("note", UNSET)

        cpu_power_spec = cls(
            limits=limits,
            readable=readable,
            note=note,
        )

        return cpu_power_spec
