from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="ChargeMode")


@_attrs_define
class ChargeMode:
    """
    Attributes:
        id (str):
        label (str):
        description (str | Unset):  Default: ''.
        limit_pct (int | None | Unset):
    """

    id: str
    label: str
    description: str | Unset = ""
    limit_pct: int | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        label = self.label

        description = self.description

        limit_pct: int | None | Unset
        if isinstance(self.limit_pct, Unset):
            limit_pct = UNSET
        else:
            limit_pct = self.limit_pct

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "id": id,
                "label": label,
            }
        )
        if description is not UNSET:
            field_dict["description"] = description
        if limit_pct is not UNSET:
            field_dict["limit_pct"] = limit_pct

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        id = d.pop("id")

        label = d.pop("label")

        description = d.pop("description", UNSET)

        def _parse_limit_pct(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        limit_pct = _parse_limit_pct(d.pop("limit_pct", UNSET))

        charge_mode = cls(
            id=id,
            label=label,
            description=description,
            limit_pct=limit_pct,
        )

        return charge_mode
