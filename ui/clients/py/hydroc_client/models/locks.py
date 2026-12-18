from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.lock_defaults import LockDefaults
    from ..models.running import Running


T = TypeVar("T", bound="Locks")


@_attrs_define
class Locks:
    """The keyboard's locks now (None: unreadable), where they're read
    from, the defaults, and the watcher that puts them in force.

        Attributes:
            available (bool):
            defaults (LockDefaults): What each lock is set to as a session starts; None: left alone.
            session_watcher (Running): A thread of the daemon's: whether it runs, and why not.
            device (None | str | Unset):
            source (None | str | Unset):
            num (bool | None | Unset):
            caps (bool | None | Unset):
            error (None | str | Unset):
    """

    available: bool
    defaults: LockDefaults
    session_watcher: Running
    device: None | str | Unset = UNSET
    source: None | str | Unset = UNSET
    num: bool | None | Unset = UNSET
    caps: bool | None | Unset = UNSET
    error: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        available = self.available

        defaults = self.defaults.to_dict()

        session_watcher = self.session_watcher.to_dict()

        device: None | str | Unset
        if isinstance(self.device, Unset):
            device = UNSET
        else:
            device = self.device

        source: None | str | Unset
        if isinstance(self.source, Unset):
            source = UNSET
        else:
            source = self.source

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

        error: None | str | Unset
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "available": available,
                "defaults": defaults,
                "session_watcher": session_watcher,
            }
        )
        if device is not UNSET:
            field_dict["device"] = device
        if source is not UNSET:
            field_dict["source"] = source
        if num is not UNSET:
            field_dict["num"] = num
        if caps is not UNSET:
            field_dict["caps"] = caps
        if error is not UNSET:
            field_dict["error"] = error

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.lock_defaults import LockDefaults
        from ..models.running import Running

        d = dict(src_dict)
        available = d.pop("available")

        defaults = LockDefaults.from_dict(d.pop("defaults"))

        session_watcher = Running.from_dict(d.pop("session_watcher"))

        def _parse_device(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        device = _parse_device(d.pop("device", UNSET))

        def _parse_source(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        source = _parse_source(d.pop("source", UNSET))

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

        def _parse_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error = _parse_error(d.pop("error", UNSET))

        locks = cls(
            available=available,
            defaults=defaults,
            session_watcher=session_watcher,
            device=device,
            source=source,
            num=num,
            caps=caps,
            error=error,
        )

        return locks
