from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

if TYPE_CHECKING:
    from ..models.risk import Risk


T = TypeVar("T", bound="GpuModeInfo")


@_attrs_define
class GpuModeInfo:
    """A mode the firmware can boot in, and what may go wrong in it.

    Attributes:
        id (str):
        label (str):
        note (str):
        risks (list[Risk]):
    """

    id: str
    label: str
    note: str
    risks: list[Risk]

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        label = self.label

        note = self.note

        risks = []
        for risks_item_data in self.risks:
            risks_item = risks_item_data.to_dict()
            risks.append(risks_item)

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "id": id,
                "label": label,
                "note": note,
                "risks": risks,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.risk import Risk

        d = dict(src_dict)
        id = d.pop("id")

        label = d.pop("label")

        note = d.pop("note")

        risks = []
        _risks = d.pop("risks")
        for risks_item_data in _risks:
            risks_item = Risk.from_dict(risks_item_data)

            risks.append(risks_item)

        gpu_mode_info = cls(
            id=id,
            label=label,
            note=note,
            risks=risks,
        )

        return gpu_mode_info
