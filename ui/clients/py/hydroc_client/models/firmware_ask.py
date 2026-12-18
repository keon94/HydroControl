from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

if TYPE_CHECKING:
    from ..models.versions import Versions


T = TypeVar("T", bound="FirmwareAsk")


@_attrs_define
class FirmwareAsk:
    """Firmware the machine's data wasn't measured on, put to the owner.

    Attributes:
        variant (str):
        name (str):
        running (Versions): A firmware's parts' versions.
        measured (Versions): A firmware's parts' versions.
        note (str):
    """

    variant: str
    name: str
    running: Versions
    measured: Versions
    note: str

    def to_dict(self) -> dict[str, Any]:
        variant = self.variant

        name = self.name

        running = self.running.to_dict()

        measured = self.measured.to_dict()

        note = self.note

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "variant": variant,
                "name": name,
                "running": running,
                "measured": measured,
                "note": note,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.versions import Versions

        d = dict(src_dict)
        variant = d.pop("variant")

        name = d.pop("name")

        running = Versions.from_dict(d.pop("running"))

        measured = Versions.from_dict(d.pop("measured"))

        note = d.pop("note")

        firmware_ask = cls(
            variant=variant,
            name=name,
            running=running,
            measured=measured,
            note=note,
        )

        return firmware_ask
