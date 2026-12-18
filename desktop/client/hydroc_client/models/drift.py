from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

if TYPE_CHECKING:
    from ..models.cpu_freq import CpuFreq
    from ..models.drift_actual_type_5 import DriftActualType5
    from ..models.drift_desired_type_5 import DriftDesiredType5
    from ..models.fan_point import FanPoint
    from ..models.tool_use import ToolUse


T = TypeVar("T", bound="Drift")


@_attrs_define
class Drift:
    """A setting the hardware doesn't hold as saved.

    Attributes:
        desired (bool | CpuFreq | DriftDesiredType5 | int | list[FanPoint] | list[ToolUse] | None | str):
        actual (bool | CpuFreq | DriftActualType5 | int | list[FanPoint] | list[ToolUse] | None | str):
    """

    desired: (
        bool
        | CpuFreq
        | DriftDesiredType5
        | int
        | list[FanPoint]
        | list[ToolUse]
        | None
        | str
    )
    actual: (
        bool
        | CpuFreq
        | DriftActualType5
        | int
        | list[FanPoint]
        | list[ToolUse]
        | None
        | str
    )

    def to_dict(self) -> dict[str, Any]:
        from ..models.cpu_freq import CpuFreq
        from ..models.drift_actual_type_5 import DriftActualType5
        from ..models.drift_desired_type_5 import DriftDesiredType5

        desired: bool | dict[str, Any] | int | list[dict[str, Any]] | None | str
        if isinstance(self.desired, CpuFreq):
            desired = self.desired.to_dict()
        elif isinstance(self.desired, list):
            desired = []
            for desired_type_4_item_data in self.desired:
                desired_type_4_item = desired_type_4_item_data.to_dict()
                desired.append(desired_type_4_item)

        elif isinstance(self.desired, DriftDesiredType5):
            desired = self.desired.to_dict()
        elif isinstance(self.desired, list):
            desired = []
            for desired_type_6_item_data in self.desired:
                desired_type_6_item = desired_type_6_item_data.to_dict()
                desired.append(desired_type_6_item)

        else:
            desired = self.desired

        actual: bool | dict[str, Any] | int | list[dict[str, Any]] | None | str
        if isinstance(self.actual, CpuFreq):
            actual = self.actual.to_dict()
        elif isinstance(self.actual, list):
            actual = []
            for actual_type_4_item_data in self.actual:
                actual_type_4_item = actual_type_4_item_data.to_dict()
                actual.append(actual_type_4_item)

        elif isinstance(self.actual, DriftActualType5):
            actual = self.actual.to_dict()
        elif isinstance(self.actual, list):
            actual = []
            for actual_type_6_item_data in self.actual:
                actual_type_6_item = actual_type_6_item_data.to_dict()
                actual.append(actual_type_6_item)

        else:
            actual = self.actual

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "desired": desired,
                "actual": actual,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.cpu_freq import CpuFreq
        from ..models.drift_actual_type_5 import DriftActualType5
        from ..models.drift_desired_type_5 import DriftDesiredType5
        from ..models.fan_point import FanPoint
        from ..models.tool_use import ToolUse

        d = dict(src_dict)

        def _parse_desired(
            data: object,
        ) -> (
            bool
            | CpuFreq
            | DriftDesiredType5
            | int
            | list[FanPoint]
            | list[ToolUse]
            | None
            | str
        ):
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                desired_type_3 = CpuFreq.from_dict(data)

                return desired_type_3
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, list):
                    raise TypeError()
                desired_type_4 = []
                _desired_type_4 = data
                for desired_type_4_item_data in _desired_type_4:
                    desired_type_4_item = FanPoint.from_dict(desired_type_4_item_data)

                    desired_type_4.append(desired_type_4_item)

                return desired_type_4
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                desired_type_5 = DriftDesiredType5.from_dict(data)

                return desired_type_5
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, list):
                    raise TypeError()
                desired_type_6 = []
                _desired_type_6 = data
                for desired_type_6_item_data in _desired_type_6:
                    desired_type_6_item = ToolUse.from_dict(desired_type_6_item_data)

                    desired_type_6.append(desired_type_6_item)

                return desired_type_6
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(
                bool
                | CpuFreq
                | DriftDesiredType5
                | int
                | list[FanPoint]
                | list[ToolUse]
                | None
                | str,
                data,
            )

        desired = _parse_desired(d.pop("desired"))

        def _parse_actual(
            data: object,
        ) -> (
            bool
            | CpuFreq
            | DriftActualType5
            | int
            | list[FanPoint]
            | list[ToolUse]
            | None
            | str
        ):
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                actual_type_3 = CpuFreq.from_dict(data)

                return actual_type_3
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, list):
                    raise TypeError()
                actual_type_4 = []
                _actual_type_4 = data
                for actual_type_4_item_data in _actual_type_4:
                    actual_type_4_item = FanPoint.from_dict(actual_type_4_item_data)

                    actual_type_4.append(actual_type_4_item)

                return actual_type_4
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                actual_type_5 = DriftActualType5.from_dict(data)

                return actual_type_5
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, list):
                    raise TypeError()
                actual_type_6 = []
                _actual_type_6 = data
                for actual_type_6_item_data in _actual_type_6:
                    actual_type_6_item = ToolUse.from_dict(actual_type_6_item_data)

                    actual_type_6.append(actual_type_6_item)

                return actual_type_6
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(
                bool
                | CpuFreq
                | DriftActualType5
                | int
                | list[FanPoint]
                | list[ToolUse]
                | None
                | str,
                data,
            )

        actual = _parse_actual(d.pop("actual"))

        drift = cls(
            desired=desired,
            actual=actual,
        )

        return drift
