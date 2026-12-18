from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="Prime")


@_attrs_define
class Prime:
    """
    Attributes:
        cancel (bool | Unset):  Default: False.
    """

    cancel: bool | Unset = False

    def to_dict(self) -> dict[str, Any]:
        cancel = self.cancel

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if cancel is not UNSET:
            field_dict["cancel"] = cancel

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        cancel = d.pop("cancel", UNSET)

        prime = cls(
            cancel=cancel,
        )

        return prime
