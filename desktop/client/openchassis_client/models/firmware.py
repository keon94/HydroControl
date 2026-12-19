from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="Firmware")


@_attrs_define
class Firmware:
    """The firmware running, and whether the machine's data was measured on it.

    Attributes:
        status (str):
        note (None | str | Unset):
        ec (None | str | Unset):
        bios (None | str | Unset):
    """

    status: str
    note: None | str | Unset = UNSET
    ec: None | str | Unset = UNSET
    bios: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        status = self.status

        note: None | str | Unset
        if isinstance(self.note, Unset):
            note = UNSET
        else:
            note = self.note

        ec: None | str | Unset
        if isinstance(self.ec, Unset):
            ec = UNSET
        else:
            ec = self.ec

        bios: None | str | Unset
        if isinstance(self.bios, Unset):
            bios = UNSET
        else:
            bios = self.bios

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "status": status,
            }
        )
        if note is not UNSET:
            field_dict["note"] = note
        if ec is not UNSET:
            field_dict["ec"] = ec
        if bios is not UNSET:
            field_dict["bios"] = bios

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        status = d.pop("status")

        def _parse_note(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        note = _parse_note(d.pop("note", UNSET))

        def _parse_ec(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        ec = _parse_ec(d.pop("ec", UNSET))

        def _parse_bios(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        bios = _parse_bios(d.pop("bios", UNSET))

        firmware = cls(
            status=status,
            note=note,
            ec=ec,
            bios=bios,
        )

        return firmware
