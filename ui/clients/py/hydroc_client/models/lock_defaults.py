from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="LockDefaults")


@_attrs_define
class LockDefaults:
    """What each lock is set to as a session starts; None: left alone.

    Attributes:
        num (bool | None | Unset):
        caps (bool | None | Unset):
    """

    num: bool | None | Unset = UNSET
    caps: bool | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        num: bool | None | Unset
        if isinstance(self.num, Unset):
            num = UNSET
        else:
            num = self.num

        caps: bool | None | Unset
        if isinstance(self.caps, Unset):
            caps = UNSET
        else:
            caps = self.caps

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if num is not UNSET:
            field_dict["num"] = num
        if caps is not UNSET:
            field_dict["caps"] = caps

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)

        def _parse_num(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        num = _parse_num(d.pop("num", UNSET))

        def _parse_caps(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        caps = _parse_caps(d.pop("caps", UNSET))

        lock_defaults = cls(
            num=num,
            caps=caps,
        )

        return lock_defaults
