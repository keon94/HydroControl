from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.firmware_ask import FirmwareAsk


T = TypeVar("T", bound="Gate")


@_attrs_define
class Gate:
    """Whether the daemon may write: "open", "ask" (with the question) or held.

    Attributes:
        state (str):
        why (str):
        ask (FirmwareAsk | None | Unset):
    """

    state: str
    why: str
    ask: FirmwareAsk | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.firmware_ask import FirmwareAsk

        state = self.state

        why = self.why

        ask: dict[str, Any] | None | Unset
        if isinstance(self.ask, Unset):
            ask = UNSET
        elif isinstance(self.ask, FirmwareAsk):
            ask = self.ask.to_dict()
        else:
            ask = self.ask

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "state": state,
                "why": why,
            }
        )
        if ask is not UNSET:
            field_dict["ask"] = ask

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.firmware_ask import FirmwareAsk

        d = dict(src_dict)
        state = d.pop("state")

        why = d.pop("why")

        def _parse_ask(data: object) -> FirmwareAsk | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                ask_type_0 = FirmwareAsk.from_dict(data)

                return ask_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(FirmwareAsk | None | Unset, data)

        ask = _parse_ask(d.pop("ask", UNSET))

        gate = cls(
            state=state,
            why=why,
            ask=ask,
        )

        return gate
