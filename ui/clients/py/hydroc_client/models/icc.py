from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.panel import Panel
    from ..models.stored_profile import StoredProfile


T = TypeVar("T", bound="Icc")


@_attrs_define
class Icc:
    """The panel, its stored profile and the Hyprland rule that uses it;
    `error` when there's no built-in panel.

        Attributes:
            panel (None | Panel | Unset):
            stored (None | StoredProfile | Unset):
            hyprland_rule (None | str | Unset):
            error (None | str | Unset):
    """

    panel: None | Panel | Unset = UNSET
    stored: None | StoredProfile | Unset = UNSET
    hyprland_rule: None | str | Unset = UNSET
    error: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.panel import Panel
        from ..models.stored_profile import StoredProfile

        panel: dict[str, Any] | None | Unset
        if isinstance(self.panel, Unset):
            panel = UNSET
        elif isinstance(self.panel, Panel):
            panel = self.panel.to_dict()
        else:
            panel = self.panel

        stored: dict[str, Any] | None | Unset
        if isinstance(self.stored, Unset):
            stored = UNSET
        elif isinstance(self.stored, StoredProfile):
            stored = self.stored.to_dict()
        else:
            stored = self.stored

        hyprland_rule: None | str | Unset
        if isinstance(self.hyprland_rule, Unset):
            hyprland_rule = UNSET
        else:
            hyprland_rule = self.hyprland_rule

        error: None | str | Unset
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if panel is not UNSET:
            field_dict["panel"] = panel
        if stored is not UNSET:
            field_dict["stored"] = stored
        if hyprland_rule is not UNSET:
            field_dict["hyprland_rule"] = hyprland_rule
        if error is not UNSET:
            field_dict["error"] = error

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.panel import Panel
        from ..models.stored_profile import StoredProfile

        d = dict(src_dict)

        def _parse_panel(data: object) -> None | Panel | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                panel_type_0 = Panel.from_dict(data)

                return panel_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | Panel | Unset, data)

        panel = _parse_panel(d.pop("panel", UNSET))

        def _parse_stored(data: object) -> None | StoredProfile | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                stored_type_0 = StoredProfile.from_dict(data)

                return stored_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | StoredProfile | Unset, data)

        stored = _parse_stored(d.pop("stored", UNSET))

        def _parse_hyprland_rule(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        hyprland_rule = _parse_hyprland_rule(d.pop("hyprland_rule", UNSET))

        def _parse_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error = _parse_error(d.pop("error", UNSET))

        icc = cls(
            panel=panel,
            stored=stored,
            hyprland_rule=hyprland_rule,
            error=error,
        )

        return icc
