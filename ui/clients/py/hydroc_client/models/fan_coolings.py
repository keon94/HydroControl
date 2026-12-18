from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

if TYPE_CHECKING:
    from ..models.fan_cooling import FanCooling


T = TypeVar("T", bound="FanCoolings")


@_attrs_define
class FanCoolings:
    """
    Attributes:
        now (str):
        kinds (list[FanCooling]):
    """

    now: str
    kinds: list[FanCooling]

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
        from ..models.fan_cooling import FanCooling

        d = dict(src_dict)
        now = d.pop("now")

        kinds = []
        _kinds = d.pop("kinds")
        for kinds_item_data in _kinds:
            kinds_item = FanCooling.from_dict(kinds_item_data)

            kinds.append(kinds_item)

        fan_coolings = cls(
            now=now,
            kinds=kinds,
        )

        return fan_coolings
