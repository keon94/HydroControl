from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="StatInfo")


@_attrs_define
class StatInfo:
    """A figure a client can show, as offered.

    Attributes:
        id (str):
        group (str):
        label (str):
        why (str):
        needs (str):
    """

    id: str
    group: str
    label: str
    why: str
    needs: str

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        group = self.group

        label = self.label

        why = self.why

        needs = self.needs

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "id": id,
                "group": group,
                "label": label,
                "why": why,
                "needs": needs,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        id = d.pop("id")

        group = d.pop("group")

        label = d.pop("label")

        why = d.pop("why")

        needs = d.pop("needs")

        stat_info = cls(
            id=id,
            group=group,
            label=label,
            why=why,
            needs=needs,
        )

        return stat_info
