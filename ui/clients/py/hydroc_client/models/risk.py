from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="Risk")


@_attrs_define
class Risk:
    """Something found that may leave the machine without a desktop in a mode.

    Attributes:
        name (str):
        detail (str):
        remedy (str):
    """

    name: str
    detail: str
    remedy: str

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        detail = self.detail

        remedy = self.remedy

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
                "detail": detail,
                "remedy": remedy,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        name = d.pop("name")

        detail = d.pop("detail")

        remedy = d.pop("remedy")

        risk = cls(
            name=name,
            detail=detail,
            remedy=remedy,
        )

        return risk
