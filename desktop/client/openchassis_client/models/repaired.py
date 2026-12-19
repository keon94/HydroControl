from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

if TYPE_CHECKING:
    from ..models.check import Check


T = TypeVar("T", bound="Repaired")


@_attrs_define
class Repaired:
    """What the repair did: whether it worked, the end of what it printed,
    and the checks after.

        Attributes:
            ok (bool):
            output (str):
            checks (list[Check]):
    """

    ok: bool
    output: str
    checks: list[Check]

    def to_dict(self) -> dict[str, Any]:
        ok = self.ok

        output = self.output

        checks = []
        for checks_item_data in self.checks:
            checks_item = checks_item_data.to_dict()
            checks.append(checks_item)

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "ok": ok,
                "output": output,
                "checks": checks,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.check import Check

        d = dict(src_dict)
        ok = d.pop("ok")

        output = d.pop("output")

        checks = []
        _checks = d.pop("checks")
        for checks_item_data in _checks:
            checks_item = Check.from_dict(checks_item_data)

            checks.append(checks_item)

        repaired = cls(
            ok=ok,
            output=output,
            checks=checks,
        )

        return repaired
