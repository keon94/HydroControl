from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="ToolUse")


@_attrs_define
class ToolUse:
    """A tool a preset runs (config/app.yaml's), with its arguments.

    Attributes:
        name (str):
        args (str):
    """

    name: str
    args: str

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        args = self.args

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
                "args": args,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        name = d.pop("name")

        args = d.pop("args")

        tool_use = cls(
            name=name,
            args=args,
        )

        return tool_use
