from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

if TYPE_CHECKING:
    from ..models.interval import Interval


T = TypeVar("T", bound="Monitoring")


@_attrs_define
class Monitoring:
    """
    Attributes:
        ec (Interval): How often a source is read, in ms, and the bounds.
        kernel (Interval): How often a source is read, in ms, and the bounds.
    """

    ec: Interval
    kernel: Interval

    def to_dict(self) -> dict[str, Any]:
        ec = self.ec.to_dict()

        kernel = self.kernel.to_dict()

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "ec": ec,
                "kernel": kernel,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.interval import Interval

        d = dict(src_dict)
        ec = Interval.from_dict(d.pop("ec"))

        kernel = Interval.from_dict(d.pop("kernel"))

        monitoring = cls(
            ec=ec,
            kernel=kernel,
        )

        return monitoring
