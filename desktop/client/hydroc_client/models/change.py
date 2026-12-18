from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.change_now_type_5 import ChangeNowType5
    from ..models.change_was_type_5 import ChangeWasType5
    from ..models.cpu_freq import CpuFreq
    from ..models.fan_point import FanPoint
    from ..models.tool_use import ToolUse


T = TypeVar("T", bound="Change")


@_attrs_define
class Change:
    """A setting written, or that would be (a dry run), and how it went.

    Attributes:
        setting (str):
        was (bool | ChangeWasType5 | CpuFreq | int | list[FanPoint] | list[ToolUse] | None | str):
        now (bool | ChangeNowType5 | CpuFreq | int | list[FanPoint] | list[ToolUse] | None | str):
        ok (bool):
        error (str | Unset):  Default: ''.
    """

    setting: str
    was: (
        bool
        | ChangeWasType5
        | CpuFreq
        | int
        | list[FanPoint]
        | list[ToolUse]
        | None
        | str
    )
    now: (
        bool
        | ChangeNowType5
        | CpuFreq
        | int
        | list[FanPoint]
        | list[ToolUse]
        | None
        | str
    )
    ok: bool
    error: str | Unset = ""

    def to_dict(self) -> dict[str, Any]:
        from ..models.change_now_type_5 import ChangeNowType5
        from ..models.change_was_type_5 import ChangeWasType5
        from ..models.cpu_freq import CpuFreq

        setting = self.setting

        was: bool | dict[str, Any] | int | list[dict[str, Any]] | None | str
        if isinstance(self.was, CpuFreq):
            was = self.was.to_dict()
        elif isinstance(self.was, list):
            was = []
            for was_type_4_item_data in self.was:
                was_type_4_item = was_type_4_item_data.to_dict()
                was.append(was_type_4_item)

        elif isinstance(self.was, ChangeWasType5):
            was = self.was.to_dict()
        elif isinstance(self.was, list):
            was = []
            for was_type_6_item_data in self.was:
                was_type_6_item = was_type_6_item_data.to_dict()
                was.append(was_type_6_item)

        else:
            was = self.was

        now: bool | dict[str, Any] | int | list[dict[str, Any]] | None | str
        if isinstance(self.now, CpuFreq):
            now = self.now.to_dict()
        elif isinstance(self.now, list):
            now = []
            for now_type_4_item_data in self.now:
                now_type_4_item = now_type_4_item_data.to_dict()
                now.append(now_type_4_item)

        elif isinstance(self.now, ChangeNowType5):
            now = self.now.to_dict()
        elif isinstance(self.now, list):
            now = []
            for now_type_6_item_data in self.now:
                now_type_6_item = now_type_6_item_data.to_dict()
                now.append(now_type_6_item)

        else:
            now = self.now

        ok = self.ok

        error = self.error

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "setting": setting,
                "was": was,
                "now": now,
                "ok": ok,
            }
        )
        if error is not UNSET:
            field_dict["error"] = error

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.change_now_type_5 import ChangeNowType5
        from ..models.change_was_type_5 import ChangeWasType5
        from ..models.cpu_freq import CpuFreq
        from ..models.fan_point import FanPoint
        from ..models.tool_use import ToolUse

        d = dict(src_dict)
        setting = d.pop("setting")

        def _parse_was(
            data: object,
        ) -> (
            bool
            | ChangeWasType5
            | CpuFreq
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
                was_type_3 = CpuFreq.from_dict(data)

                return was_type_3
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, list):
                    raise TypeError()
                was_type_4 = []
                _was_type_4 = data
                for was_type_4_item_data in _was_type_4:
                    was_type_4_item = FanPoint.from_dict(was_type_4_item_data)

                    was_type_4.append(was_type_4_item)

                return was_type_4
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                was_type_5 = ChangeWasType5.from_dict(data)

                return was_type_5
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, list):
                    raise TypeError()
                was_type_6 = []
                _was_type_6 = data
                for was_type_6_item_data in _was_type_6:
                    was_type_6_item = ToolUse.from_dict(was_type_6_item_data)

                    was_type_6.append(was_type_6_item)

                return was_type_6
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(
                bool
                | ChangeWasType5
                | CpuFreq
                | int
                | list[FanPoint]
                | list[ToolUse]
                | None
                | str,
                data,
            )

        was = _parse_was(d.pop("was"))

        def _parse_now(
            data: object,
        ) -> (
            bool
            | ChangeNowType5
            | CpuFreq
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
                now_type_3 = CpuFreq.from_dict(data)

                return now_type_3
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, list):
                    raise TypeError()
                now_type_4 = []
                _now_type_4 = data
                for now_type_4_item_data in _now_type_4:
                    now_type_4_item = FanPoint.from_dict(now_type_4_item_data)

                    now_type_4.append(now_type_4_item)

                return now_type_4
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                now_type_5 = ChangeNowType5.from_dict(data)

                return now_type_5
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, list):
                    raise TypeError()
                now_type_6 = []
                _now_type_6 = data
                for now_type_6_item_data in _now_type_6:
                    now_type_6_item = ToolUse.from_dict(now_type_6_item_data)

                    now_type_6.append(now_type_6_item)

                return now_type_6
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(
                bool
                | ChangeNowType5
                | CpuFreq
                | int
                | list[FanPoint]
                | list[ToolUse]
                | None
                | str,
                data,
            )

        now = _parse_now(d.pop("now"))

        ok = d.pop("ok")

        error = d.pop("error", UNSET)

        change = cls(
            setting=setting,
            was=was,
            now=now,
            ok=ok,
            error=error,
        )

        return change
