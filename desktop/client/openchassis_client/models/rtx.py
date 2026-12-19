from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="Rtx")


@_attrs_define
class Rtx:
    """The discrete GPU: its runtime PM state, how long awake and, while
    it is, why: whether the driver lets it sleep (runtime_d3), the displays
    lit on it, and the processes holding it open.

        Attributes:
            present (bool):
            state (None | str | Unset):
            awake_s (int | None | Unset):
            runtime_d3 (bool | None | Unset):
            displays (list[str] | None | Unset):
            holders (list[str] | None | Unset):
    """

    present: bool
    state: None | str | Unset = UNSET
    awake_s: int | None | Unset = UNSET
    runtime_d3: bool | None | Unset = UNSET
    displays: list[str] | None | Unset = UNSET
    holders: list[str] | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        present = self.present

        state: None | str | Unset
        if isinstance(self.state, Unset):
            state = UNSET
        else:
            state = self.state

        awake_s: int | None | Unset
        if isinstance(self.awake_s, Unset):
            awake_s = UNSET
        else:
            awake_s = self.awake_s

        runtime_d3: bool | None | Unset
        if isinstance(self.runtime_d3, Unset):
            runtime_d3 = UNSET
        else:
            runtime_d3 = self.runtime_d3

        displays: list[str] | None | Unset
        if isinstance(self.displays, Unset):
            displays = UNSET
        elif isinstance(self.displays, list):
            displays = self.displays

        else:
            displays = self.displays

        holders: list[str] | None | Unset
        if isinstance(self.holders, Unset):
            holders = UNSET
        elif isinstance(self.holders, list):
            holders = self.holders

        else:
            holders = self.holders

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "present": present,
            }
        )
        if state is not UNSET:
            field_dict["state"] = state
        if awake_s is not UNSET:
            field_dict["awake_s"] = awake_s
        if runtime_d3 is not UNSET:
            field_dict["runtime_d3"] = runtime_d3
        if displays is not UNSET:
            field_dict["displays"] = displays
        if holders is not UNSET:
            field_dict["holders"] = holders

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        present = d.pop("present")

        def _parse_state(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        state = _parse_state(d.pop("state", UNSET))

        def _parse_awake_s(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        awake_s = _parse_awake_s(d.pop("awake_s", UNSET))

        def _parse_runtime_d3(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        runtime_d3 = _parse_runtime_d3(d.pop("runtime_d3", UNSET))

        def _parse_displays(data: object) -> list[str] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                displays_type_0 = cast(list[str], data)

                return displays_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[str] | None | Unset, data)

        displays = _parse_displays(d.pop("displays", UNSET))

        def _parse_holders(data: object) -> list[str] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                holders_type_0 = cast(list[str], data)

                return holders_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[str] | None | Unset, data)

        holders = _parse_holders(d.pop("holders", UNSET))

        rtx = cls(
            present=present,
            state=state,
            awake_s=awake_s,
            runtime_d3=runtime_d3,
            displays=displays,
            holders=holders,
        )

        return rtx
