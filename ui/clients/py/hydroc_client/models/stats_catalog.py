from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

if TYPE_CHECKING:
    from ..models.stat_info import StatInfo


T = TypeVar("T", bound="StatsCatalog")


@_attrs_define
class StatsCatalog:
    """
    Attributes:
        groups (list[str]):
        stats (list[StatInfo]):
    """

    groups: list[str]
    stats: list[StatInfo]

    def to_dict(self) -> dict[str, Any]:
        groups = self.groups

        stats = []
        for stats_item_data in self.stats:
            stats_item = stats_item_data.to_dict()
            stats.append(stats_item)

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "groups": groups,
                "stats": stats,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.stat_info import StatInfo

        d = dict(src_dict)
        groups = cast(list[str], d.pop("groups"))

        stats = []
        _stats = d.pop("stats")
        for stats_item_data in _stats:
            stats_item = StatInfo.from_dict(stats_item_data)

            stats.append(stats_item)

        stats_catalog = cls(
            groups=groups,
            stats=stats,
        )

        return stats_catalog
