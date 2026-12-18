from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.events_hub_watches import EventsHubWatches


T = TypeVar("T", bound="EventsHub")


@_attrs_define
class EventsHub:
    """The events hub: the kernel's and logind's, and the states it follows.

    Attributes:
        running (bool):
        uevents (int):
        resumes (int):
        watches (EventsHubWatches):
        error (None | str | Unset):
    """

    running: bool
    uevents: int
    resumes: int
    watches: EventsHubWatches
    error: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        running = self.running

        uevents = self.uevents

        resumes = self.resumes

        watches = self.watches.to_dict()

        error: None | str | Unset
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "running": running,
                "uevents": uevents,
                "resumes": resumes,
                "watches": watches,
            }
        )
        if error is not UNSET:
            field_dict["error"] = error

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.events_hub_watches import EventsHubWatches

        d = dict(src_dict)
        running = d.pop("running")

        uevents = d.pop("uevents")

        resumes = d.pop("resumes")

        watches = EventsHubWatches.from_dict(d.pop("watches"))

        def _parse_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error = _parse_error(d.pop("error", UNSET))

        events_hub = cls(
            running=running,
            uevents=uevents,
            resumes=resumes,
            watches=watches,
            error=error,
        )

        return events_hub
