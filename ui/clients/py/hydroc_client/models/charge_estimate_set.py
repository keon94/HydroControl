from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

if TYPE_CHECKING:
    from ..models.charge_estimate import ChargeEstimate


T = TypeVar("T", bound="ChargeEstimateSet")


@_attrs_define
class ChargeEstimateSet:
    """
    Attributes:
        ok (bool):
        charge_estimate (ChargeEstimate): How many of the EC's steps the battery's rate is averaged over.
    """

    ok: bool
    charge_estimate: ChargeEstimate

    def to_dict(self) -> dict[str, Any]:
        ok = self.ok

        charge_estimate = self.charge_estimate.to_dict()

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "ok": ok,
                "charge_estimate": charge_estimate,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.charge_estimate import ChargeEstimate

        d = dict(src_dict)
        ok = d.pop("ok")

        charge_estimate = ChargeEstimate.from_dict(d.pop("charge_estimate"))

        charge_estimate_set = cls(
            ok=ok,
            charge_estimate=charge_estimate,
        )

        return charge_estimate_set
