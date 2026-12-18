from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="ChargeEstimate")


@_attrs_define
class ChargeEstimate:
    """How many of the EC's steps the battery's rate is averaged over.

    Attributes:
        samples (int):
        min_ (int):
        max_ (int):
        default (int):
    """

    samples: int
    min_: int
    max_: int
    default: int

    def to_dict(self) -> dict[str, Any]:
        samples = self.samples

        min_ = self.min_

        max_ = self.max_

        default = self.default

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "samples": samples,
                "min": min_,
                "max": max_,
                "default": default,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        samples = d.pop("samples")

        min_ = d.pop("min")

        max_ = d.pop("max")

        default = d.pop("default")

        charge_estimate = cls(
            samples=samples,
            min_=min_,
            max_=max_,
            default=default,
        )

        return charge_estimate
