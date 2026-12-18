from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.settings import Settings


T = TypeVar("T", bound="Apply")


@_attrs_define
class Apply:
    """Bring the hardware to `settings`, or to the saved profile; with
    `persist`, saved as the new intent; with `dry_run`, only say what
    would change.

        Attributes:
            settings (None | Settings | Unset):
            persist (bool | Unset):  Default: False.
            dry_run (bool | Unset):  Default: False.
    """

    settings: None | Settings | Unset = UNSET
    persist: bool | Unset = False
    dry_run: bool | Unset = False

    def to_dict(self) -> dict[str, Any]:
        from ..models.settings import Settings

        settings: dict[str, Any] | None | Unset
        if isinstance(self.settings, Unset):
            settings = UNSET
        elif isinstance(self.settings, Settings):
            settings = self.settings.to_dict()
        else:
            settings = self.settings

        persist = self.persist

        dry_run = self.dry_run

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if settings is not UNSET:
            field_dict["settings"] = settings
        if persist is not UNSET:
            field_dict["persist"] = persist
        if dry_run is not UNSET:
            field_dict["dry_run"] = dry_run

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.settings import Settings

        d = dict(src_dict)

        def _parse_settings(data: object) -> None | Settings | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                settings_type_0 = Settings.from_dict(data)

                return settings_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | Settings | Unset, data)

        settings = _parse_settings(d.pop("settings", UNSET))

        persist = d.pop("persist", UNSET)

        dry_run = d.pop("dry_run", UNSET)

        apply = cls(
            settings=settings,
            persist=persist,
            dry_run=dry_run,
        )

        return apply
