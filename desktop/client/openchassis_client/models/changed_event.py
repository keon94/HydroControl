from __future__ import annotations

from collections.abc import Mapping
from typing import (
    Any,
    Literal,
    TypeVar,
    cast,
)

from attrs import define as _attrs_define
from typing_extensions import Self

from ..models.changed_event_topics_item import ChangedEventTopicsItem
from ..types import UNSET, Unset

T = TypeVar("T", bound="ChangedEvent")


@_attrs_define
class ChangedEvent:
    """What may have changed and why: a client sends those parts' GETs
    again. On connecting, every part: the client has nothing yet.

        Attributes:
            topics (list[ChangedEventTopicsItem]):
            cause (str):
            kind (Literal['changed'] | Unset):  Default: 'changed'.
    """

    topics: list[ChangedEventTopicsItem]
    cause: str
    kind: Literal["changed"] | Unset = "changed"

    def to_dict(self) -> dict[str, Any]:
        topics = []
        for topics_item_data in self.topics:
            topics_item = topics_item_data.value
            topics.append(topics_item)

        cause = self.cause

        kind = self.kind

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "topics": topics,
                "cause": cause,
            }
        )
        if kind is not UNSET:
            field_dict["kind"] = kind

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        topics = []
        _topics = d.pop("topics")
        for topics_item_data in _topics:
            topics_item = ChangedEventTopicsItem(topics_item_data)

            topics.append(topics_item)

        cause = d.pop("cause")

        kind = cast(Literal["changed"] | Unset, d.pop("kind", UNSET))
        if kind != "changed" and not isinstance(kind, Unset):
            raise ValueError(f"kind must match const 'changed', got '{kind}'")

        changed_event = cls(
            topics=topics,
            cause=cause,
            kind=kind,
        )

        return changed_event
