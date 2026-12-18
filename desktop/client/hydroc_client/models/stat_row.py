from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="StatRow")


@_attrs_define
class StatRow:
    """A figure as shown now.

    Attributes:
        id (str):
        group (str):
        text (str):
        label (str):
        why (str):
    """

    id: str
    group: str
    text: str
    label: str
    why: str

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        group = self.group

        text = self.text

        label = self.label

        why = self.why

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "id": id,
                "group": group,
                "text": text,
                "label": label,
                "why": why,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        id = d.pop("id")

        group = d.pop("group")

        text = d.pop("text")

        label = d.pop("label")

        why = d.pop("why")

        stat_row = cls(
            id=id,
            group=group,
            text=text,
            label=label,
            why=why,
        )

        return stat_row
