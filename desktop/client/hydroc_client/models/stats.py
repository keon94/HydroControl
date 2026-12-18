from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

if TYPE_CHECKING:
    from ..models.stat_row import StatRow


T = TypeVar("T", bound="Stats")


@_attrs_define
class Stats:
    """The figures asked for, the count of presets put in force, and how
    soon to ask again.

        Attributes:
            rows (list[StatRow]):
            preset_seq (int):
            poll_ms (int):
    """

    rows: list[StatRow]
    preset_seq: int
    poll_ms: int

    def to_dict(self) -> dict[str, Any]:
        rows = []
        for rows_item_data in self.rows:
            rows_item = rows_item_data.to_dict()
            rows.append(rows_item)

        preset_seq = self.preset_seq

        poll_ms = self.poll_ms

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "rows": rows,
                "preset_seq": preset_seq,
                "poll_ms": poll_ms,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.stat_row import StatRow

        d = dict(src_dict)
        rows = []
        _rows = d.pop("rows")
        for rows_item_data in _rows:
            rows_item = StatRow.from_dict(rows_item_data)

            rows.append(rows_item)

        preset_seq = d.pop("preset_seq")

        poll_ms = d.pop("poll_ms")

        stats = cls(
            rows=rows,
            preset_seq=preset_seq,
            poll_ms=poll_ms,
        )

        return stats
