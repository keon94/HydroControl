from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

if TYPE_CHECKING:
    from ..models.cpu_freq import CpuFreq
    from ..models.difference_found_type_5 import DifferenceFoundType5
    from ..models.difference_intent_type_5 import DifferenceIntentType5
    from ..models.fan_point import FanPoint
    from ..models.tool_use import ToolUse


T = TypeVar("T", bound="Difference")


@_attrs_define
class Difference:
    """A setting the hardware held otherwise than last asked.

    Attributes:
        setting (str):
        intent (bool | CpuFreq | DifferenceIntentType5 | int | list[FanPoint] | list[ToolUse] | None | str):
        found (bool | CpuFreq | DifferenceFoundType5 | int | list[FanPoint] | list[ToolUse] | None | str):
    """

    setting: str
    intent: (
        bool
        | CpuFreq
        | DifferenceIntentType5
        | int
        | list[FanPoint]
        | list[ToolUse]
        | None
        | str
    )
    found: (
        bool
        | CpuFreq
        | DifferenceFoundType5
        | int
        | list[FanPoint]
        | list[ToolUse]
        | None
        | str
    )

    def to_dict(self) -> dict[str, Any]:
        from ..models.cpu_freq import CpuFreq
        from ..models.difference_found_type_5 import DifferenceFoundType5
        from ..models.difference_intent_type_5 import DifferenceIntentType5

        setting = self.setting

        intent: bool | dict[str, Any] | int | list[dict[str, Any]] | None | str
        if isinstance(self.intent, CpuFreq):
            intent = self.intent.to_dict()
        elif isinstance(self.intent, list):
            intent = []
            for intent_type_4_item_data in self.intent:
                intent_type_4_item = intent_type_4_item_data.to_dict()
                intent.append(intent_type_4_item)

        elif isinstance(self.intent, DifferenceIntentType5):
            intent = self.intent.to_dict()
        elif isinstance(self.intent, list):
            intent = []
            for intent_type_6_item_data in self.intent:
                intent_type_6_item = intent_type_6_item_data.to_dict()
                intent.append(intent_type_6_item)

        else:
            intent = self.intent

        found: bool | dict[str, Any] | int | list[dict[str, Any]] | None | str
        if isinstance(self.found, CpuFreq):
            found = self.found.to_dict()
        elif isinstance(self.found, list):
            found = []
            for found_type_4_item_data in self.found:
                found_type_4_item = found_type_4_item_data.to_dict()
                found.append(found_type_4_item)

        elif isinstance(self.found, DifferenceFoundType5):
            found = self.found.to_dict()
        elif isinstance(self.found, list):
            found = []
            for found_type_6_item_data in self.found:
                found_type_6_item = found_type_6_item_data.to_dict()
                found.append(found_type_6_item)

        else:
            found = self.found

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "setting": setting,
                "intent": intent,
                "found": found,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.cpu_freq import CpuFreq
        from ..models.difference_found_type_5 import DifferenceFoundType5
        from ..models.difference_intent_type_5 import DifferenceIntentType5
        from ..models.fan_point import FanPoint
        from ..models.tool_use import ToolUse

        d = dict(src_dict)
        setting = d.pop("setting")

        def _parse_intent(
            data: object,
        ) -> (
            bool
            | CpuFreq
            | DifferenceIntentType5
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
                intent_type_3 = CpuFreq.from_dict(data)

                return intent_type_3
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, list):
                    raise TypeError()
                intent_type_4 = []
                _intent_type_4 = data
                for intent_type_4_item_data in _intent_type_4:
                    intent_type_4_item = FanPoint.from_dict(intent_type_4_item_data)

                    intent_type_4.append(intent_type_4_item)

                return intent_type_4
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                intent_type_5 = DifferenceIntentType5.from_dict(data)

                return intent_type_5
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, list):
                    raise TypeError()
                intent_type_6 = []
                _intent_type_6 = data
                for intent_type_6_item_data in _intent_type_6:
                    intent_type_6_item = ToolUse.from_dict(intent_type_6_item_data)

                    intent_type_6.append(intent_type_6_item)

                return intent_type_6
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(
                bool
                | CpuFreq
                | DifferenceIntentType5
                | int
                | list[FanPoint]
                | list[ToolUse]
                | None
                | str,
                data,
            )

        intent = _parse_intent(d.pop("intent"))

        def _parse_found(
            data: object,
        ) -> (
            bool
            | CpuFreq
            | DifferenceFoundType5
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
                found_type_3 = CpuFreq.from_dict(data)

                return found_type_3
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, list):
                    raise TypeError()
                found_type_4 = []
                _found_type_4 = data
                for found_type_4_item_data in _found_type_4:
                    found_type_4_item = FanPoint.from_dict(found_type_4_item_data)

                    found_type_4.append(found_type_4_item)

                return found_type_4
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                found_type_5 = DifferenceFoundType5.from_dict(data)

                return found_type_5
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, list):
                    raise TypeError()
                found_type_6 = []
                _found_type_6 = data
                for found_type_6_item_data in _found_type_6:
                    found_type_6_item = ToolUse.from_dict(found_type_6_item_data)

                    found_type_6.append(found_type_6_item)

                return found_type_6
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(
                bool
                | CpuFreq
                | DifferenceFoundType5
                | int
                | list[FanPoint]
                | list[ToolUse]
                | None
                | str,
                data,
            )

        found = _parse_found(d.pop("found"))

        difference = cls(
            setting=setting,
            intent=intent,
            found=found,
        )

        return difference
