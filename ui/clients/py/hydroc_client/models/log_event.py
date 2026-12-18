from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

T = TypeVar("T", bound="LogEvent")


@_attrs_define
class LogEvent:
    """An event's data: one log line, numbered in order of arrival within
    its run (the daemon's start); the event's id is "<run>-<seq>".

        Attributes:
            seq (int):
            t (float):
            level (str):
            name (str):
            msg (str):
            run (str):
    """

    seq: int
    t: float
    level: str
    name: str
    msg: str
    run: str

    def to_dict(self) -> dict[str, Any]:
        seq = self.seq

        t = self.t

        level = self.level

        name = self.name

        msg = self.msg

        run = self.run

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "seq": seq,
                "t": t,
                "level": level,
                "name": name,
                "msg": msg,
                "run": run,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        seq = d.pop("seq")

        t = d.pop("t")

        level = d.pop("level")

        name = d.pop("name")

        msg = d.pop("msg")

        run = d.pop("run")

        log_event = cls(
            seq=seq,
            t=t,
            level=level,
            name=name,
            msg=msg,
            run=run,
        )

        return log_event
