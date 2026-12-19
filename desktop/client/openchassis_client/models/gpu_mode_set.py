from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="GpuModeSet")


@_attrs_define
class GpuModeSet:
    """
    Attributes:
        ok (bool):
        changed (bool):
        mode (str):
        message (str):
        was (None | str | Unset):
        recovery (None | str | Unset):
    """

    ok: bool
    changed: bool
    mode: str
    message: str
    was: None | str | Unset = UNSET
    recovery: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        ok = self.ok

        changed = self.changed

        mode = self.mode

        message = self.message

        was: None | str | Unset
        if isinstance(self.was, Unset):
            was = UNSET
        else:
            was = self.was

        recovery: None | str | Unset
        if isinstance(self.recovery, Unset):
            recovery = UNSET
        else:
            recovery = self.recovery

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "ok": ok,
                "changed": changed,
                "mode": mode,
                "message": message,
            }
        )
        if was is not UNSET:
            field_dict["was"] = was
        if recovery is not UNSET:
            field_dict["recovery"] = recovery

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        ok = d.pop("ok")

        changed = d.pop("changed")

        mode = d.pop("mode")

        message = d.pop("message")

        def _parse_was(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        was = _parse_was(d.pop("was", UNSET))

        def _parse_recovery(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        recovery = _parse_recovery(d.pop("recovery", UNSET))

        gpu_mode_set = cls(
            ok=ok,
            changed=changed,
            mode=mode,
            message=message,
            was=was,
            recovery=recovery,
        )

        return gpu_mode_set
