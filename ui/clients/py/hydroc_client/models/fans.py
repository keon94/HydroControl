from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.fan_coolings import FanCoolings
    from ..models.fan_profile import FanProfile
    from ..models.fans_by_cooling_type_0 import FansByCoolingType0
    from ..models.fans_curves_type_0 import FansCurvesType0
    from ..models.fans_presets import FansPresets


T = TypeVar("T", bound="Fans")


@_attrs_define
class Fans:
    """The curves' shape and limits and the machine's presets; whether
    they're the system's, or being read or written (`busy`); the curves in
    force by fan; the profiles of the cooling in force and of each cooling,
    and which is in force. Limits are None where the machine has no curves.

        Attributes:
            supported (bool):
            system (bool):
            fans (list[str]):
            presets (FansPresets):
            note (str):
            why (None | str | Unset):
            busy (None | str | Unset):
            min_duty (int | None | Unset):
            max_temp_c (int | None | Unset):
            min_points (int | None | Unset):
            max_points (int | None | Unset):
            curves (FansCurvesType0 | None | Unset):
            profiles (list[FanProfile] | None | Unset):
            by_cooling (FansByCoolingType0 | None | Unset):
            active_profile (None | str | Unset):
            cooling (FanCoolings | None | Unset):
    """

    supported: bool
    system: bool
    fans: list[str]
    presets: FansPresets
    note: str
    why: None | str | Unset = UNSET
    busy: None | str | Unset = UNSET
    min_duty: int | None | Unset = UNSET
    max_temp_c: int | None | Unset = UNSET
    min_points: int | None | Unset = UNSET
    max_points: int | None | Unset = UNSET
    curves: FansCurvesType0 | None | Unset = UNSET
    profiles: list[FanProfile] | None | Unset = UNSET
    by_cooling: FansByCoolingType0 | None | Unset = UNSET
    active_profile: None | str | Unset = UNSET
    cooling: FanCoolings | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.fan_coolings import FanCoolings
        from ..models.fans_by_cooling_type_0 import FansByCoolingType0
        from ..models.fans_curves_type_0 import FansCurvesType0

        supported = self.supported

        system = self.system

        fans = self.fans

        presets = self.presets.to_dict()

        note = self.note

        why: None | str | Unset
        if isinstance(self.why, Unset):
            why = UNSET
        else:
            why = self.why

        busy: None | str | Unset
        if isinstance(self.busy, Unset):
            busy = UNSET
        else:
            busy = self.busy

        min_duty: int | None | Unset
        if isinstance(self.min_duty, Unset):
            min_duty = UNSET
        else:
            min_duty = self.min_duty

        max_temp_c: int | None | Unset
        if isinstance(self.max_temp_c, Unset):
            max_temp_c = UNSET
        else:
            max_temp_c = self.max_temp_c

        min_points: int | None | Unset
        if isinstance(self.min_points, Unset):
            min_points = UNSET
        else:
            min_points = self.min_points

        max_points: int | None | Unset
        if isinstance(self.max_points, Unset):
            max_points = UNSET
        else:
            max_points = self.max_points

        curves: dict[str, Any] | None | Unset
        if isinstance(self.curves, Unset):
            curves = UNSET
        elif isinstance(self.curves, FansCurvesType0):
            curves = self.curves.to_dict()
        else:
            curves = self.curves

        profiles: list[dict[str, Any]] | None | Unset
        if isinstance(self.profiles, Unset):
            profiles = UNSET
        elif isinstance(self.profiles, list):
            profiles = []
            for profiles_type_0_item_data in self.profiles:
                profiles_type_0_item = profiles_type_0_item_data.to_dict()
                profiles.append(profiles_type_0_item)

        else:
            profiles = self.profiles

        by_cooling: dict[str, Any] | None | Unset
        if isinstance(self.by_cooling, Unset):
            by_cooling = UNSET
        elif isinstance(self.by_cooling, FansByCoolingType0):
            by_cooling = self.by_cooling.to_dict()
        else:
            by_cooling = self.by_cooling

        active_profile: None | str | Unset
        if isinstance(self.active_profile, Unset):
            active_profile = UNSET
        else:
            active_profile = self.active_profile

        cooling: dict[str, Any] | None | Unset
        if isinstance(self.cooling, Unset):
            cooling = UNSET
        elif isinstance(self.cooling, FanCoolings):
            cooling = self.cooling.to_dict()
        else:
            cooling = self.cooling

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "supported": supported,
                "system": system,
                "fans": fans,
                "presets": presets,
                "note": note,
            }
        )
        if why is not UNSET:
            field_dict["why"] = why
        if busy is not UNSET:
            field_dict["busy"] = busy
        if min_duty is not UNSET:
            field_dict["min_duty"] = min_duty
        if max_temp_c is not UNSET:
            field_dict["max_temp_c"] = max_temp_c
        if min_points is not UNSET:
            field_dict["min_points"] = min_points
        if max_points is not UNSET:
            field_dict["max_points"] = max_points
        if curves is not UNSET:
            field_dict["curves"] = curves
        if profiles is not UNSET:
            field_dict["profiles"] = profiles
        if by_cooling is not UNSET:
            field_dict["by_cooling"] = by_cooling
        if active_profile is not UNSET:
            field_dict["active_profile"] = active_profile
        if cooling is not UNSET:
            field_dict["cooling"] = cooling

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.fan_coolings import FanCoolings
        from ..models.fan_profile import FanProfile
        from ..models.fans_by_cooling_type_0 import FansByCoolingType0
        from ..models.fans_curves_type_0 import FansCurvesType0
        from ..models.fans_presets import FansPresets

        d = dict(src_dict)
        supported = d.pop("supported")

        system = d.pop("system")

        fans = cast(list[str], d.pop("fans"))

        presets = FansPresets.from_dict(d.pop("presets"))

        note = d.pop("note")

        def _parse_why(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        why = _parse_why(d.pop("why", UNSET))

        def _parse_busy(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        busy = _parse_busy(d.pop("busy", UNSET))

        def _parse_min_duty(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        min_duty = _parse_min_duty(d.pop("min_duty", UNSET))

        def _parse_max_temp_c(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        max_temp_c = _parse_max_temp_c(d.pop("max_temp_c", UNSET))

        def _parse_min_points(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        min_points = _parse_min_points(d.pop("min_points", UNSET))

        def _parse_max_points(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        max_points = _parse_max_points(d.pop("max_points", UNSET))

        def _parse_curves(data: object) -> FansCurvesType0 | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                curves_type_0 = FansCurvesType0.from_dict(data)

                return curves_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(FansCurvesType0 | None | Unset, data)

        curves = _parse_curves(d.pop("curves", UNSET))

        def _parse_profiles(data: object) -> list[FanProfile] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                profiles_type_0 = []
                _profiles_type_0 = data
                for profiles_type_0_item_data in _profiles_type_0:
                    profiles_type_0_item = FanProfile.from_dict(
                        profiles_type_0_item_data
                    )

                    profiles_type_0.append(profiles_type_0_item)

                return profiles_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[FanProfile] | None | Unset, data)

        profiles = _parse_profiles(d.pop("profiles", UNSET))

        def _parse_by_cooling(data: object) -> FansByCoolingType0 | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                by_cooling_type_0 = FansByCoolingType0.from_dict(data)

                return by_cooling_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(FansByCoolingType0 | None | Unset, data)

        by_cooling = _parse_by_cooling(d.pop("by_cooling", UNSET))

        def _parse_active_profile(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        active_profile = _parse_active_profile(d.pop("active_profile", UNSET))

        def _parse_cooling(data: object) -> FanCoolings | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                cooling_type_0 = FanCoolings.from_dict(data)

                return cooling_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(FanCoolings | None | Unset, data)

        cooling = _parse_cooling(d.pop("cooling", UNSET))

        fans = cls(
            supported=supported,
            system=system,
            fans=fans,
            presets=presets,
            note=note,
            why=why,
            busy=busy,
            min_duty=min_duty,
            max_temp_c=max_temp_c,
            min_points=min_points,
            max_points=max_points,
            curves=curves,
            profiles=profiles,
            by_cooling=by_cooling,
            active_profile=active_profile,
            cooling=cooling,
        )

        return fans
