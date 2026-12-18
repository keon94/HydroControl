from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="PerKeyApplied")


@_attrs_define
class PerKeyApplied:
    """How many keys were set, and the ids no key has.

    Attributes:
        ok (bool):
        keys (int):
        error (None | str | Unset):
        unmapped (list[str] | None | Unset):
        saved (bool | None | Unset):
        corrected (bool | None | Unset):
    """

    ok: bool
    keys: int
    error: None | str | Unset = UNSET
    unmapped: list[str] | None | Unset = UNSET
    saved: bool | None | Unset = UNSET
    corrected: bool | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        ok = self.ok

        keys = self.keys

        error: None | str | Unset
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        unmapped: list[str] | None | Unset
        if isinstance(self.unmapped, Unset):
            unmapped = UNSET
        elif isinstance(self.unmapped, list):
            unmapped = self.unmapped

        else:
            unmapped = self.unmapped

        saved: bool | None | Unset
        if isinstance(self.saved, Unset):
            saved = UNSET
        else:
            saved = self.saved

        corrected: bool | None | Unset
        if isinstance(self.corrected, Unset):
            corrected = UNSET
        else:
            corrected = self.corrected

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "ok": ok,
                "keys": keys,
            }
        )
        if error is not UNSET:
            field_dict["error"] = error
        if unmapped is not UNSET:
            field_dict["unmapped"] = unmapped
        if saved is not UNSET:
            field_dict["saved"] = saved
        if corrected is not UNSET:
            field_dict["corrected"] = corrected

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        ok = d.pop("ok")

        keys = d.pop("keys")

        def _parse_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error = _parse_error(d.pop("error", UNSET))

        def _parse_unmapped(data: object) -> list[str] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                unmapped_type_0 = cast(list[str], data)

                return unmapped_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[str] | None | Unset, data)

        unmapped = _parse_unmapped(d.pop("unmapped", UNSET))

        def _parse_saved(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        saved = _parse_saved(d.pop("saved", UNSET))

        def _parse_corrected(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        corrected = _parse_corrected(d.pop("corrected", UNSET))

        per_key_applied = cls(
            ok=ok,
            keys=keys,
            error=error,
            unmapped=unmapped,
            saved=saved,
            corrected=corrected,
        )

        return per_key_applied
