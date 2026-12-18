from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.events_hub import EventsHub


T = TypeVar("T", bound="Watcher")


@_attrs_define
class Watcher:
    """What follows the power source, with the events hub under it.

    Attributes:
        running (bool):
        events (EventsHub): The events hub: the kernel's and logind's, and the states it follows.
        error (None | str | Unset):
    """

    running: bool
    events: EventsHub
    error: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        running = self.running

        events = self.events.to_dict()

        error: None | str | Unset
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "running": running,
                "events": events,
            }
        )
        if error is not UNSET:
            field_dict["error"] = error

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.events_hub import EventsHub

        d = dict(src_dict)
        running = d.pop("running")

        events = EventsHub.from_dict(d.pop("events"))

        def _parse_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error = _parse_error(d.pop("error", UNSET))

        watcher = cls(
            running=running,
            events=events,
            error=error,
        )

        return watcher
