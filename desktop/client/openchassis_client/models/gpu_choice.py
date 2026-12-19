from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="GpuChoice")


@_attrs_define
class GpuChoice:
    """The mode to boot in next; `confirm`, as this writes non-volatile
    firmware; `acknowledge_risks`, past what preflight found.

        Attributes:
            mode (str):
            confirm (bool | Unset):  Default: False.
            acknowledge_risks (bool | Unset):  Default: False.
    """

    mode: str
    confirm: bool | Unset = False
    acknowledge_risks: bool | Unset = False

    def to_dict(self) -> dict[str, Any]:
        mode = self.mode

        confirm = self.confirm

        acknowledge_risks = self.acknowledge_risks

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "mode": mode,
            }
        )
        if confirm is not UNSET:
            field_dict["confirm"] = confirm
        if acknowledge_risks is not UNSET:
            field_dict["acknowledge_risks"] = acknowledge_risks

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        mode = d.pop("mode")

        confirm = d.pop("confirm", UNSET)

        acknowledge_risks = d.pop("acknowledge_risks", UNSET)

        gpu_choice = cls(
            mode=mode,
            confirm=confirm,
            acknowledge_risks=acknowledge_risks,
        )

        return gpu_choice
