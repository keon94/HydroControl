from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="ToolRun")


@_attrs_define
class ToolRun:
    """How a tool last went, with what it said.

    Attributes:
        name (str):
        args (str):
        ok (bool):
        said (str):
    """

    name: str
    args: str
    ok: bool
    said: str

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        args = self.args

        ok = self.ok

        said = self.said

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
                "args": args,
                "ok": ok,
                "said": said,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        name = d.pop("name")

        args = d.pop("args")

        ok = d.pop("ok")

        said = d.pop("said")

        tool_run = cls(
            name=name,
            args=args,
            ok=ok,
            said=said,
        )

        return tool_run
