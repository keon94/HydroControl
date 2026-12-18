from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="Check")


@_attrs_define
class Check:
    """One check of the install and the hardware.

    Attributes:
        name (str):
        ok (bool):
        detail (str):
        optional (bool):
        unknown (bool):
        needs_root (bool):
        remedy (None | str | Unset):
        repair (None | str | Unset):
    """

    name: str
    ok: bool
    detail: str
    optional: bool
    unknown: bool
    needs_root: bool
    remedy: None | str | Unset = UNSET
    repair: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        ok = self.ok

        detail = self.detail

        optional = self.optional

        unknown = self.unknown

        needs_root = self.needs_root

        remedy: None | str | Unset
        if isinstance(self.remedy, Unset):
            remedy = UNSET
        else:
            remedy = self.remedy

        repair: None | str | Unset
        if isinstance(self.repair, Unset):
            repair = UNSET
        else:
            repair = self.repair

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
                "ok": ok,
                "detail": detail,
                "optional": optional,
                "unknown": unknown,
                "needs_root": needs_root,
            }
        )
        if remedy is not UNSET:
            field_dict["remedy"] = remedy
        if repair is not UNSET:
            field_dict["repair"] = repair

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        name = d.pop("name")

        ok = d.pop("ok")

        detail = d.pop("detail")

        optional = d.pop("optional")

        unknown = d.pop("unknown")

        needs_root = d.pop("needs_root")

        def _parse_remedy(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        remedy = _parse_remedy(d.pop("remedy", UNSET))

        def _parse_repair(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        repair = _parse_repair(d.pop("repair", UNSET))

        check = cls(
            name=name,
            ok=ok,
            detail=detail,
            optional=optional,
            unknown=unknown,
            needs_root=needs_root,
            remedy=remedy,
            repair=repair,
        )

        return check
