from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.icc import Icc


T = TypeVar("T", bound="IccFetched")


@_attrs_define
class IccFetched:
    """
    Attributes:
        ok (bool):
        error (None | str | Unset):
        icc (Icc | None | Unset):
    """

    ok: bool
    error: None | str | Unset = UNSET
    icc: Icc | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.icc import Icc

        ok = self.ok

        error: None | str | Unset
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        icc: dict[str, Any] | None | Unset
        if isinstance(self.icc, Unset):
            icc = UNSET
        elif isinstance(self.icc, Icc):
            icc = self.icc.to_dict()
        else:
            icc = self.icc

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "ok": ok,
            }
        )
        if error is not UNSET:
            field_dict["error"] = error
        if icc is not UNSET:
            field_dict["icc"] = icc

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.icc import Icc

        d = dict(src_dict)
        ok = d.pop("ok")

        def _parse_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error = _parse_error(d.pop("error", UNSET))

        def _parse_icc(data: object) -> Icc | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                icc_type_0 = Icc.from_dict(data)

                return icc_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(Icc | None | Unset, data)

        icc = _parse_icc(d.pop("icc", UNSET))

        icc_fetched = cls(
            ok=ok,
            error=error,
            icc=icc,
        )

        return icc_fetched
