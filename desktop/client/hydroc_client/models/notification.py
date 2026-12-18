from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="Notification")


@_attrs_define
class Notification:
    """A message the dock sent: when (seconds since the epoch), its bytes.

    Attributes:
        t (float):
        hex_ (str):
        len_ (int):
    """

    t: float
    hex_: str
    len_: int

    def to_dict(self) -> dict[str, Any]:
        t = self.t

        hex_ = self.hex_

        len_ = self.len_

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "t": t,
                "hex": hex_,
                "len": len_,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        t = d.pop("t")

        hex_ = d.pop("hex")

        len_ = d.pop("len")

        notification = cls(
            t=t,
            hex_=hex_,
            len_=len_,
        )

        return notification
