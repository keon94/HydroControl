from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="Failure")


@_attrs_define
class Failure:
    """A request that didn't do what it asked, and why. A refusal by the
    guard says which: `token` when the token was missing or wrong, `held`
    while the firmware gate holds every write.

        Attributes:
            error (str):
            ok (bool | Unset):  Default: False.
            token (bool | None | Unset):
            held (bool | None | Unset):
    """

    error: str
    ok: bool | Unset = False
    token: bool | None | Unset = UNSET
    held: bool | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        error = self.error

        ok = self.ok

        token: bool | None | Unset
        if isinstance(self.token, Unset):
            token = UNSET
        else:
            token = self.token

        held: bool | None | Unset
        if isinstance(self.held, Unset):
            held = UNSET
        else:
            held = self.held

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "error": error,
            }
        )
        if ok is not UNSET:
            field_dict["ok"] = ok
        if token is not UNSET:
            field_dict["token"] = token
        if held is not UNSET:
            field_dict["held"] = held

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        error = d.pop("error")

        ok = d.pop("ok", UNSET)

        def _parse_token(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        token = _parse_token(d.pop("token", UNSET))

        def _parse_held(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        held = _parse_held(d.pop("held", UNSET))

        failure = cls(
            error=error,
            ok=ok,
            token=token,
            held=held,
        )

        return failure
