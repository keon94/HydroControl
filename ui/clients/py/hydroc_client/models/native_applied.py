from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.change import Change
    from ..models.state import State


T = TypeVar("T", bound="NativeApplied")


@_attrs_define
class NativeApplied:
    """
    Attributes:
        ok (bool):
        native_mode (str):
        changes (list[Change]):
        state (State): What the hardware holds. A key is there only when the machine has the
            setting; None when it has it but it couldn't be read, or it's the
            firmware's own.
        active (None | str | Unset):
        boost (bool | None | Unset):
    """

    ok: bool
    native_mode: str
    changes: list[Change]
    state: State
    active: None | str | Unset = UNSET
    boost: bool | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        ok = self.ok

        native_mode = self.native_mode

        changes = []
        for changes_item_data in self.changes:
            changes_item = changes_item_data.to_dict()
            changes.append(changes_item)

        state = self.state.to_dict()

        active: None | str | Unset
        if isinstance(self.active, Unset):
            active = UNSET
        else:
            active = self.active

        boost: bool | None | Unset
        if isinstance(self.boost, Unset):
            boost = UNSET
        else:
            boost = self.boost

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "ok": ok,
                "native_mode": native_mode,
                "changes": changes,
                "state": state,
            }
        )
        if active is not UNSET:
            field_dict["active"] = active
        if boost is not UNSET:
            field_dict["boost"] = boost

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.change import Change
        from ..models.state import State

        d = dict(src_dict)
        ok = d.pop("ok")

        native_mode = d.pop("native_mode")

        changes = []
        _changes = d.pop("changes")
        for changes_item_data in _changes:
            changes_item = Change.from_dict(changes_item_data)

            changes.append(changes_item)

        state = State.from_dict(d.pop("state"))

        def _parse_active(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        active = _parse_active(d.pop("active", UNSET))

        def _parse_boost(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        boost = _parse_boost(d.pop("boost", UNSET))

        native_applied = cls(
            ok=ok,
            native_mode=native_mode,
            changes=changes,
            state=state,
            active=active,
            boost=boost,
        )

        return native_applied
