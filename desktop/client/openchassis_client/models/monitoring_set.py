from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

if TYPE_CHECKING:
    from ..models.monitoring import Monitoring


T = TypeVar("T", bound="MonitoringSet")


@_attrs_define
class MonitoringSet:
    """
    Attributes:
        ok (bool):
        monitoring (Monitoring):
    """

    ok: bool
    monitoring: Monitoring

    def to_dict(self) -> dict[str, Any]:
        ok = self.ok

        monitoring = self.monitoring.to_dict()

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "ok": ok,
                "monitoring": monitoring,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.monitoring import Monitoring

        d = dict(src_dict)
        ok = d.pop("ok")

        monitoring = Monitoring.from_dict(d.pop("monitoring"))

        monitoring_set = cls(
            ok=ok,
            monitoring=monitoring,
        )

        return monitoring_set
