from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="GateAnswer")


@_attrs_define
class GateAnswer:
    """The owner's answer: "ignore", "ignore_once" or "exit".

    Attributes:
        choice (str | Unset):  Default: ''.
    """

    choice: str | Unset = ""

    def to_dict(self) -> dict[str, Any]:
        choice = self.choice

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if choice is not UNSET:
            field_dict["choice"] = choice

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        choice = d.pop("choice", UNSET)

        gate_answer = cls(
            choice=choice,
        )

        return gate_answer
