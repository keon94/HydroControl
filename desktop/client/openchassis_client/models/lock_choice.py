from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..models.lock_choice_lock import LockChoiceLock
from ..types import UNSET, Unset

T = TypeVar("T", bound="LockChoice")


@_attrs_define
class LockChoice:
    """true or false sets the lock now and saves it as the default; null
    clears the default and touches nothing.

        Attributes:
            lock (LockChoiceLock):
            on (bool | None | Unset):
    """

    lock: LockChoiceLock
    on: bool | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        lock = self.lock.value

        on: bool | None | Unset
        if isinstance(self.on, Unset):
            on = UNSET
        else:
            on = self.on

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "lock": lock,
            }
        )
        if on is not UNSET:
            field_dict["on"] = on

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        lock = LockChoiceLock(d.pop("lock"))

        def _parse_on(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        on = _parse_on(d.pop("on", UNSET))

        lock_choice = cls(
            lock=lock,
            on=on,
        )

        return lock_choice
