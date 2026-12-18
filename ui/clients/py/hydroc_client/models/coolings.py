from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

if TYPE_CHECKING:
    from ..models.cooling import Cooling


T = TypeVar("T", bound="Coolings")


@_attrs_define
class Coolings:
    """The cooling in force and those the machine can be in.

    Attributes:
        now (str):
        kinds (list[Cooling]):
    """

    now: str
    kinds: list[Cooling]

    def to_dict(self) -> dict[str, Any]:
        now = self.now

        kinds = []
        for kinds_item_data in self.kinds:
            kinds_item = kinds_item_data.to_dict()
            kinds.append(kinds_item)

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "now": now,
                "kinds": kinds,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.cooling import Cooling

        d = dict(src_dict)
        now = d.pop("now")

        kinds = []
        _kinds = d.pop("kinds")
        for kinds_item_data in _kinds:
            kinds_item = Cooling.from_dict(kinds_item_data)

            kinds.append(kinds_item)

        coolings = cls(
            now=now,
            kinds=kinds,
        )

        return coolings
