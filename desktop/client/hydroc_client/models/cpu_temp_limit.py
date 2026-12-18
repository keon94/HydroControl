from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.cpu_temp_limit_spec import CpuTempLimitSpec


T = TypeVar("T", bound="CpuTempLimit")


@_attrs_define
class CpuTempLimit:
    """
    Attributes:
        supported (bool):
        system (bool):
        why (None | str | Unset):
        spec (CpuTempLimitSpec | None | Unset):
    """

    supported: bool
    system: bool
    why: None | str | Unset = UNSET
    spec: CpuTempLimitSpec | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.cpu_temp_limit_spec import CpuTempLimitSpec

        supported = self.supported

        system = self.system

        why: None | str | Unset
        if isinstance(self.why, Unset):
            why = UNSET
        else:
            why = self.why

        spec: dict[str, Any] | None | Unset
        if isinstance(self.spec, Unset):
            spec = UNSET
        elif isinstance(self.spec, CpuTempLimitSpec):
            spec = self.spec.to_dict()
        else:
            spec = self.spec

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "supported": supported,
                "system": system,
            }
        )
        if why is not UNSET:
            field_dict["why"] = why
        if spec is not UNSET:
            field_dict["spec"] = spec

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.cpu_temp_limit_spec import CpuTempLimitSpec

        d = dict(src_dict)
        supported = d.pop("supported")

        system = d.pop("system")

        def _parse_why(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        why = _parse_why(d.pop("why", UNSET))

        def _parse_spec(data: object) -> CpuTempLimitSpec | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                spec_type_0 = CpuTempLimitSpec.from_dict(data)

                return spec_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(CpuTempLimitSpec | None | Unset, data)

        spec = _parse_spec(d.pop("spec", UNSET))

        cpu_temp_limit = cls(
            supported=supported,
            system=system,
            why=why,
            spec=spec,
        )

        return cpu_temp_limit
