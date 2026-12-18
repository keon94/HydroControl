from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="ApplyRun")


@_attrs_define
class ApplyRun:
    """How an apply the service ran went: why, when (seconds since the
    epoch), and what it changed, or why it failed.

        Attributes:
            reason (str):
            at (float):
            ok (bool):
            error (None | str | Unset):
            changes (list[str] | None | Unset):
    """

    reason: str
    at: float
    ok: bool
    error: None | str | Unset = UNSET
    changes: list[str] | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        reason = self.reason

        at = self.at

        ok = self.ok

        error: None | str | Unset
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        changes: list[str] | None | Unset
        if isinstance(self.changes, Unset):
            changes = UNSET
        elif isinstance(self.changes, list):
            changes = self.changes

        else:
            changes = self.changes

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "reason": reason,
                "at": at,
                "ok": ok,
            }
        )
        if error is not UNSET:
            field_dict["error"] = error
        if changes is not UNSET:
            field_dict["changes"] = changes

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        reason = d.pop("reason")

        at = d.pop("at")

        ok = d.pop("ok")

        def _parse_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error = _parse_error(d.pop("error", UNSET))

        def _parse_changes(data: object) -> list[str] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                changes_type_0 = cast(list[str], data)

                return changes_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[str] | None | Unset, data)

        changes = _parse_changes(d.pop("changes", UNSET))

        apply_run = cls(
            reason=reason,
            at=at,
            ok=ok,
            error=error,
            changes=changes,
        )

        return apply_run
