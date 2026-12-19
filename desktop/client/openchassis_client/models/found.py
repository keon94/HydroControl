from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.difference import Difference
    from ..models.state import State


T = TypeVar("T", bound="Found")


@_attrs_define
class Found:
    """What the hardware held before the boot apply wrote to it; `none`
    when nothing was kept.

        Attributes:
            none (bool | None | Unset):
            when (None | str | Unset):
            reason (None | str | Unset):
            found (None | State | Unset):
            differences (list[Difference] | None | Unset):
            saved_to (None | str | Unset):
    """

    none: bool | None | Unset = UNSET
    when: None | str | Unset = UNSET
    reason: None | str | Unset = UNSET
    found: None | State | Unset = UNSET
    differences: list[Difference] | None | Unset = UNSET
    saved_to: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.state import State

        none: bool | None | Unset
        if isinstance(self.none, Unset):
            none = UNSET
        else:
            none = self.none

        when: None | str | Unset
        if isinstance(self.when, Unset):
            when = UNSET
        else:
            when = self.when

        reason: None | str | Unset
        if isinstance(self.reason, Unset):
            reason = UNSET
        else:
            reason = self.reason

        found: dict[str, Any] | None | Unset
        if isinstance(self.found, Unset):
            found = UNSET
        elif isinstance(self.found, State):
            found = self.found.to_dict()
        else:
            found = self.found

        differences: list[dict[str, Any]] | None | Unset
        if isinstance(self.differences, Unset):
            differences = UNSET
        elif isinstance(self.differences, list):
            differences = []
            for differences_type_0_item_data in self.differences:
                differences_type_0_item = differences_type_0_item_data.to_dict()
                differences.append(differences_type_0_item)

        else:
            differences = self.differences

        saved_to: None | str | Unset
        if isinstance(self.saved_to, Unset):
            saved_to = UNSET
        else:
            saved_to = self.saved_to

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if none is not UNSET:
            field_dict["none"] = none
        if when is not UNSET:
            field_dict["when"] = when
        if reason is not UNSET:
            field_dict["reason"] = reason
        if found is not UNSET:
            field_dict["found"] = found
        if differences is not UNSET:
            field_dict["differences"] = differences
        if saved_to is not UNSET:
            field_dict["saved_to"] = saved_to

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.difference import Difference
        from ..models.state import State

        d = dict(src_dict)

        def _parse_none(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        none = _parse_none(d.pop("none", UNSET))

        def _parse_when(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        when = _parse_when(d.pop("when", UNSET))

        def _parse_reason(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        reason = _parse_reason(d.pop("reason", UNSET))

        def _parse_found(data: object) -> None | State | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                found_type_0 = State.from_dict(data)

                return found_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | State | Unset, data)

        found = _parse_found(d.pop("found", UNSET))

        def _parse_differences(data: object) -> list[Difference] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                differences_type_0 = []
                _differences_type_0 = data
                for differences_type_0_item_data in _differences_type_0:
                    differences_type_0_item = Difference.from_dict(
                        differences_type_0_item_data
                    )

                    differences_type_0.append(differences_type_0_item)

                return differences_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[Difference] | None | Unset, data)

        differences = _parse_differences(d.pop("differences", UNSET))

        def _parse_saved_to(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        saved_to = _parse_saved_to(d.pop("saved_to", UNSET))

        found = cls(
            none=none,
            when=when,
            reason=reason,
            found=found,
            differences=differences,
            saved_to=saved_to,
        )

        return found
