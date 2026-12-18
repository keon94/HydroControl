from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

if TYPE_CHECKING:
    from ..models.tool_runs_runs import ToolRunsRuns


T = TypeVar("T", bound="ToolRuns")


@_attrs_define
class ToolRuns:
    """
    Attributes:
        ok (bool):
        runs (ToolRunsRuns):
    """

    ok: bool
    runs: ToolRunsRuns

    def to_dict(self) -> dict[str, Any]:
        ok = self.ok

        runs = self.runs.to_dict()

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "ok": ok,
                "runs": runs,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.tool_runs_runs import ToolRunsRuns

        d = dict(src_dict)
        ok = d.pop("ok")

        runs = ToolRunsRuns.from_dict(d.pop("runs"))

        tool_runs = cls(
            ok=ok,
            runs=runs,
        )

        return tool_runs
