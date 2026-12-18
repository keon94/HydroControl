from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.change import Change
    from ..models.state import State


T = TypeVar("T", bound="Applied")


@_attrs_define
class Applied:
    """What changed, whether all of it took, the state after, and where it
    was saved (or why not).

        Attributes:
            changes (list[Change]):
            ok (bool):
            state (State): What the hardware holds. A key is there only when the machine has the
                setting; None when it has it but it couldn't be read, or it's the
                firmware's own.
            persisted (None | str | Unset):
    """

    changes: list[Change]
    ok: bool
    state: State
    persisted: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        changes = []
        for changes_item_data in self.changes:
            changes_item = changes_item_data.to_dict()
            changes.append(changes_item)

        ok = self.ok

        state = self.state.to_dict()

        persisted: None | str | Unset
        if isinstance(self.persisted, Unset):
            persisted = UNSET
        else:
            persisted = self.persisted

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "changes": changes,
                "ok": ok,
                "state": state,
            }
        )
        if persisted is not UNSET:
            field_dict["persisted"] = persisted

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.change import Change
        from ..models.state import State

        d = dict(src_dict)
        changes = []
        _changes = d.pop("changes")
        for changes_item_data in _changes:
            changes_item = Change.from_dict(changes_item_data)

            changes.append(changes_item)

        ok = d.pop("ok")

        state = State.from_dict(d.pop("state"))

        def _parse_persisted(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        persisted = _parse_persisted(d.pop("persisted", UNSET))

        applied = cls(
            changes=changes,
            ok=ok,
            state=state,
            persisted=persisted,
        )

        return applied
