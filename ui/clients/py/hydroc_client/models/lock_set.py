from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.locks import Locks


T = TypeVar("T", bound="LockSet")


@_attrs_define
class LockSet:
    """How the lock went (`was` and `now`), where the default was saved
    (or why not), and the locks after.

        Attributes:
            ok (bool):
            lock (str):
            locks (Locks): The keyboard's locks now (None: unreadable), where they're read
                from, the defaults, and the watcher that puts them in force.
            error (None | str | Unset):
            was (bool | None | Unset):
            now (bool | None | Unset):
            changed (bool | None | Unset):
            persisted (None | str | Unset):
    """

    ok: bool
    lock: str
    locks: Locks
    error: None | str | Unset = UNSET
    was: bool | None | Unset = UNSET
    now: bool | None | Unset = UNSET
    changed: bool | None | Unset = UNSET
    persisted: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        ok = self.ok

        lock = self.lock

        locks = self.locks.to_dict()

        error: None | str | Unset
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        was: bool | None | Unset
        if isinstance(self.was, Unset):
            was = UNSET
        else:
            was = self.was

        now: bool | None | Unset
        if isinstance(self.now, Unset):
            now = UNSET
        else:
            now = self.now

        changed: bool | None | Unset
        if isinstance(self.changed, Unset):
            changed = UNSET
        else:
            changed = self.changed

        persisted: None | str | Unset
        if isinstance(self.persisted, Unset):
            persisted = UNSET
        else:
            persisted = self.persisted

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "ok": ok,
                "lock": lock,
                "locks": locks,
            }
        )
        if error is not UNSET:
            field_dict["error"] = error
        if was is not UNSET:
            field_dict["was"] = was
        if now is not UNSET:
            field_dict["now"] = now
        if changed is not UNSET:
            field_dict["changed"] = changed
        if persisted is not UNSET:
            field_dict["persisted"] = persisted

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.locks import Locks

        d = dict(src_dict)
        ok = d.pop("ok")

        lock = d.pop("lock")

        locks = Locks.from_dict(d.pop("locks"))

        def _parse_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error = _parse_error(d.pop("error", UNSET))

        def _parse_was(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        was = _parse_was(d.pop("was", UNSET))

        def _parse_now(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        now = _parse_now(d.pop("now", UNSET))

        def _parse_changed(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        changed = _parse_changed(d.pop("changed", UNSET))

        def _parse_persisted(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        persisted = _parse_persisted(d.pop("persisted", UNSET))

        lock_set = cls(
            ok=ok,
            lock=lock,
            locks=locks,
            error=error,
            was=was,
            now=now,
            changed=changed,
            persisted=persisted,
        )

        return lock_set
