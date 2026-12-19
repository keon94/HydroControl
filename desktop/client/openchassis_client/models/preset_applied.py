from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.change import Change
    from ..models.on_power import OnPower
    from ..models.preset_info import PresetInfo
    from ..models.state import State


T = TypeVar("T", bound="PresetApplied")


@_attrs_define
class PresetApplied:
    """A preset put in force: whether all of it took, in which cooling, what
    changed and the state after.

        Attributes:
            presets (list[PresetInfo]):
            on_power (OnPower): The preset put in force on each power source; None for none.
            ok (bool):
            preset (str):
            cooling (str):
            changes (list[Change]):
            state (State): What the hardware holds. A key is there only when the machine has the
                setting; None when it has it but it couldn't be read, or it's the
                firmware's own.
            applied (None | str | Unset):
    """

    presets: list[PresetInfo]
    on_power: OnPower
    ok: bool
    preset: str
    cooling: str
    changes: list[Change]
    state: State
    applied: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        presets = []
        for presets_item_data in self.presets:
            presets_item = presets_item_data.to_dict()
            presets.append(presets_item)

        on_power = self.on_power.to_dict()

        ok = self.ok

        preset = self.preset

        cooling = self.cooling

        changes = []
        for changes_item_data in self.changes:
            changes_item = changes_item_data.to_dict()
            changes.append(changes_item)

        state = self.state.to_dict()

        applied: None | str | Unset
        if isinstance(self.applied, Unset):
            applied = UNSET
        else:
            applied = self.applied

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "presets": presets,
                "on_power": on_power,
                "ok": ok,
                "preset": preset,
                "cooling": cooling,
                "changes": changes,
                "state": state,
            }
        )
        if applied is not UNSET:
            field_dict["applied"] = applied

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.change import Change
        from ..models.on_power import OnPower
        from ..models.preset_info import PresetInfo
        from ..models.state import State

        d = dict(src_dict)
        presets = []
        _presets = d.pop("presets")
        for presets_item_data in _presets:
            presets_item = PresetInfo.from_dict(presets_item_data)

            presets.append(presets_item)

        on_power = OnPower.from_dict(d.pop("on_power"))

        ok = d.pop("ok")

        preset = d.pop("preset")

        cooling = d.pop("cooling")

        changes = []
        _changes = d.pop("changes")
        for changes_item_data in _changes:
            changes_item = Change.from_dict(changes_item_data)

            changes.append(changes_item)

        state = State.from_dict(d.pop("state"))

        def _parse_applied(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        applied = _parse_applied(d.pop("applied", UNSET))

        preset_applied = cls(
            presets=presets,
            on_power=on_power,
            ok=ok,
            preset=preset,
            cooling=cooling,
            changes=changes,
            state=state,
            applied=applied,
        )

        return preset_applied
