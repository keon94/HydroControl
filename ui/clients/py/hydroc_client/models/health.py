from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

if TYPE_CHECKING:
    from ..models.check import Check


T = TypeVar("T", bound="Health")


@_attrs_define
class Health:
    """
    Attributes:
        checks (list[Check]):
        ok (bool):
        failed (int):
        repairable (bool):
    """

    checks: list[Check]
    ok: bool
    failed: int
    repairable: bool

    def to_dict(self) -> dict[str, Any]:
        checks = []
        for checks_item_data in self.checks:
            checks_item = checks_item_data.to_dict()
            checks.append(checks_item)

        ok = self.ok

        failed = self.failed

        repairable = self.repairable

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "checks": checks,
                "ok": ok,
                "failed": failed,
                "repairable": repairable,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.check import Check

        d = dict(src_dict)
        checks = []
        _checks = d.pop("checks")
        for checks_item_data in _checks:
            checks_item = Check.from_dict(checks_item_data)

            checks.append(checks_item)

        ok = d.pop("ok")

        failed = d.pop("failed")

        repairable = d.pop("repairable")

        health = cls(
            checks=checks,
            ok=ok,
            failed=failed,
            repairable=repairable,
        )

        return health
