from __future__ import annotations

from collections.abc import Mapping
from typing import (
    TYPE_CHECKING,
    Any,
    Literal,
    TypeVar,
    cast,
)

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.stats import Stats


T = TypeVar("T", bound="StatsEvent")


@_attrs_define
class StatsEvent:
    """The figures the stream was opened for, once a sample: what
    /api/stats answers.

        Attributes:
            stats (Stats): The figures asked for, the count of presets put in force, and how
                soon to ask again.
            kind (Literal['stats'] | Unset):  Default: 'stats'.
    """

    stats: Stats
    kind: Literal["stats"] | Unset = "stats"

    def to_dict(self) -> dict[str, Any]:
        stats = self.stats.to_dict()

        kind = self.kind

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "stats": stats,
            }
        )
        if kind is not UNSET:
            field_dict["kind"] = kind

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.stats import Stats

        d = dict(src_dict)
        stats = Stats.from_dict(d.pop("stats"))

        kind = cast(Literal["stats"] | Unset, d.pop("kind", UNSET))
        if kind != "stats" and not isinstance(kind, Unset):
            raise ValueError(f"kind must match const 'stats', got '{kind}'")

        stats_event = cls(
            stats=stats,
            kind=kind,
        )

        return stats_event
