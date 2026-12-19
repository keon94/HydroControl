from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="MonitoringChoice")


@_attrs_define
class MonitoringChoice:
    """How often to read each source, in ms; one left out is unchanged.

    Attributes:
        ec (int | None | Unset):
        kernel (int | None | Unset):
    """

    ec: int | None | Unset = UNSET
    kernel: int | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        ec: int | None | Unset
        if isinstance(self.ec, Unset):
            ec = UNSET
        else:
            ec = self.ec

        kernel: int | None | Unset
        if isinstance(self.kernel, Unset):
            kernel = UNSET
        else:
            kernel = self.kernel

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if ec is not UNSET:
            field_dict["ec"] = ec
        if kernel is not UNSET:
            field_dict["kernel"] = kernel

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)

        def _parse_ec(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        ec = _parse_ec(d.pop("ec", UNSET))

        def _parse_kernel(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        kernel = _parse_kernel(d.pop("kernel", UNSET))

        monitoring_choice = cls(
            ec=ec,
            kernel=kernel,
        )

        return monitoring_choice
