from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

if TYPE_CHECKING:
    from ..models.charge_estimate import ChargeEstimate
    from ..models.monitoring import Monitoring
    from ..models.settings import Settings
    from ..models.state import State
    from ..models.state_reply_drift import StateReplyDrift
    from ..models.status import Status


T = TypeVar("T", bound="StateReply")


@_attrs_define
class StateReply:
    """The hardware, the saved settings and where from, the drift between
    them (by setting) from one reading; with what is there, the intervals,
    and the page's build (it reloads when that changes).

        Attributes:
            state (State): What the hardware holds. A key is there only when the machine has the
                setting; None when it has it but it couldn't be read, or it's the
                firmware's own.
            profile (Settings): What the user asked for: the saved profile's settings, or those a
                request gives (a key left out is a setting not given). The profile's
                stores (presets, fan and dock profiles) have routes of their own.
            profile_source (str):
            drift (StateReplyDrift):
            status (Status): What is there: the driver, the readers, the machine.
            monitoring (Monitoring):
            charge_estimate (ChargeEstimate): How many of the EC's steps the battery's rate is averaged over.
            ui (str):
    """

    state: State
    profile: Settings
    profile_source: str
    drift: StateReplyDrift
    status: Status
    monitoring: Monitoring
    charge_estimate: ChargeEstimate
    ui: str

    def to_dict(self) -> dict[str, Any]:
        state = self.state.to_dict()

        profile = self.profile.to_dict()

        profile_source = self.profile_source

        drift = self.drift.to_dict()

        status = self.status.to_dict()

        monitoring = self.monitoring.to_dict()

        charge_estimate = self.charge_estimate.to_dict()

        ui = self.ui

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "state": state,
                "profile": profile,
                "profile_source": profile_source,
                "drift": drift,
                "status": status,
                "monitoring": monitoring,
                "charge_estimate": charge_estimate,
                "ui": ui,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.charge_estimate import ChargeEstimate
        from ..models.monitoring import Monitoring
        from ..models.settings import Settings
        from ..models.state import State
        from ..models.state_reply_drift import StateReplyDrift
        from ..models.status import Status

        d = dict(src_dict)
        state = State.from_dict(d.pop("state"))

        profile = Settings.from_dict(d.pop("profile"))

        profile_source = d.pop("profile_source")

        drift = StateReplyDrift.from_dict(d.pop("drift"))

        status = Status.from_dict(d.pop("status"))

        monitoring = Monitoring.from_dict(d.pop("monitoring"))

        charge_estimate = ChargeEstimate.from_dict(d.pop("charge_estimate"))

        ui = d.pop("ui")

        state_reply = cls(
            state=state,
            profile=profile,
            profile_source=profile_source,
            drift=drift,
            status=status,
            monitoring=monitoring,
            charge_estimate=charge_estimate,
            ui=ui,
        )

        return state_reply
