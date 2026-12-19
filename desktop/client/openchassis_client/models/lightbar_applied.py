from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="LightbarApplied")


@_attrs_define
class LightbarApplied:
    """The bar's mode, and where it was saved as intent (or why not).

    Attributes:
        ok (bool):
        mode (str):
        error (None | str | Unset):
        persisted (None | str | Unset):
    """

    ok: bool
    mode: str
    error: None | str | Unset = UNSET
    persisted: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        ok = self.ok

        mode = self.mode

        error: None | str | Unset
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        persisted: None | str | Unset
        if isinstance(self.persisted, Unset):
            persisted = UNSET
        else:
            persisted = self.persisted

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "ok": ok,
                "mode": mode,
            }
        )
        if error is not UNSET:
            field_dict["error"] = error
        if persisted is not UNSET:
            field_dict["persisted"] = persisted

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        ok = d.pop("ok")

        mode = d.pop("mode")

        def _parse_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error = _parse_error(d.pop("error", UNSET))

        def _parse_persisted(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        persisted = _parse_persisted(d.pop("persisted", UNSET))

        lightbar_applied = cls(
            ok=ok,
            mode=mode,
            error=error,
            persisted=persisted,
        )

        return lightbar_applied
