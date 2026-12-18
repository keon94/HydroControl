from __future__ import annotations

from collections.abc import Mapping
from typing import (
    TYPE_CHECKING,
    Any,
    Literal,
    TypeVar,
    cast,
)

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.telemetry import Telemetry


T = TypeVar("T", bound="TelemetryEvent")


@_attrs_define
class TelemetryEvent:
    """The readings, once a sample: what /api/telemetry answers.

    Attributes:
        telemetry (Telemetry): The readings: the kernel's, the EC's (its sensors by the machine's
            ids, with their unit's suffix: cpu_temp_c, fan1_rpm), the battery's and,
            when asked, the GPU's; with what a window follows (the count of presets
            put in force, of fan curve changes, the cooling, the gate). A reading
            not taken yet is absent; one that failed, None.
        kind (Literal['telemetry'] | Unset):  Default: 'telemetry'.
    """

    telemetry: Telemetry
    kind: Literal["telemetry"] | Unset = "telemetry"

    def to_dict(self) -> dict[str, Any]:
        telemetry = self.telemetry.to_dict()

        kind = self.kind

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "telemetry": telemetry,
            }
        )
        if kind is not UNSET:
            field_dict["kind"] = kind

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.telemetry import Telemetry

        d = dict(src_dict)
        telemetry = Telemetry.from_dict(d.pop("telemetry"))

        kind = cast(Literal["telemetry"] | Unset, d.pop("kind", UNSET))
        if kind != "telemetry" and not isinstance(kind, Unset):
            raise ValueError(f"kind must match const 'telemetry', got '{kind}'")

        telemetry_event = cls(
            telemetry=telemetry,
            kind=kind,
        )

        return telemetry_event
