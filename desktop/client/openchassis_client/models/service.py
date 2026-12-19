from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.apply_run import ApplyRun
    from ..models.service_watches_type_0 import ServiceWatchesType0


T = TypeVar("T", bound="Service")


@_attrs_define
class Service:
    """One thing the daemon runs: whether it runs, since when, why not;
    and what some say of themselves (the apply's last run, the dock's
    link, the events hub's counts and watches).

        Attributes:
            running (bool):
            since (float | None | Unset):
            error (None | str | Unset):
            status_error (None | str | Unset):
            last (ApplyRun | None | Unset):
            linked (bool | None | Unset):
            why (None | str | Unset):
            connected (bool | None | Unset):
            address (None | str | Unset):
            uevents (int | None | Unset):
            resumes (int | None | Unset):
            watches (None | ServiceWatchesType0 | Unset):
    """

    running: bool
    since: float | None | Unset = UNSET
    error: None | str | Unset = UNSET
    status_error: None | str | Unset = UNSET
    last: ApplyRun | None | Unset = UNSET
    linked: bool | None | Unset = UNSET
    why: None | str | Unset = UNSET
    connected: bool | None | Unset = UNSET
    address: None | str | Unset = UNSET
    uevents: int | None | Unset = UNSET
    resumes: int | None | Unset = UNSET
    watches: None | ServiceWatchesType0 | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.apply_run import ApplyRun
        from ..models.service_watches_type_0 import ServiceWatchesType0

        running = self.running

        since: float | None | Unset
        if isinstance(self.since, Unset):
            since = UNSET
        else:
            since = self.since

        error: None | str | Unset
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        status_error: None | str | Unset
        if isinstance(self.status_error, Unset):
            status_error = UNSET
        else:
            status_error = self.status_error

        last: dict[str, Any] | None | Unset
        if isinstance(self.last, Unset):
            last = UNSET
        elif isinstance(self.last, ApplyRun):
            last = self.last.to_dict()
        else:
            last = self.last

        linked: bool | None | Unset
        if isinstance(self.linked, Unset):
            linked = UNSET
        else:
            linked = self.linked

        why: None | str | Unset
        if isinstance(self.why, Unset):
            why = UNSET
        else:
            why = self.why

        connected: bool | None | Unset
        if isinstance(self.connected, Unset):
            connected = UNSET
        else:
            connected = self.connected

        address: None | str | Unset
        if isinstance(self.address, Unset):
            address = UNSET
        else:
            address = self.address

        uevents: int | None | Unset
        if isinstance(self.uevents, Unset):
            uevents = UNSET
        else:
            uevents = self.uevents

        resumes: int | None | Unset
        if isinstance(self.resumes, Unset):
            resumes = UNSET
        else:
            resumes = self.resumes

        watches: dict[str, Any] | None | Unset
        if isinstance(self.watches, Unset):
            watches = UNSET
        elif isinstance(self.watches, ServiceWatchesType0):
            watches = self.watches.to_dict()
        else:
            watches = self.watches

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "running": running,
            }
        )
        if since is not UNSET:
            field_dict["since"] = since
        if error is not UNSET:
            field_dict["error"] = error
        if status_error is not UNSET:
            field_dict["status_error"] = status_error
        if last is not UNSET:
            field_dict["last"] = last
        if linked is not UNSET:
            field_dict["linked"] = linked
        if why is not UNSET:
            field_dict["why"] = why
        if connected is not UNSET:
            field_dict["connected"] = connected
        if address is not UNSET:
            field_dict["address"] = address
        if uevents is not UNSET:
            field_dict["uevents"] = uevents
        if resumes is not UNSET:
            field_dict["resumes"] = resumes
        if watches is not UNSET:
            field_dict["watches"] = watches

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.apply_run import ApplyRun
        from ..models.service_watches_type_0 import ServiceWatchesType0

        d = dict(src_dict)
        running = d.pop("running")

        def _parse_since(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        since = _parse_since(d.pop("since", UNSET))

        def _parse_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error = _parse_error(d.pop("error", UNSET))

        def _parse_status_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        status_error = _parse_status_error(d.pop("status_error", UNSET))

        def _parse_last(data: object) -> ApplyRun | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                last_type_0 = ApplyRun.from_dict(data)

                return last_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(ApplyRun | None | Unset, data)

        last = _parse_last(d.pop("last", UNSET))

        def _parse_linked(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        linked = _parse_linked(d.pop("linked", UNSET))

        def _parse_why(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        why = _parse_why(d.pop("why", UNSET))

        def _parse_connected(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        connected = _parse_connected(d.pop("connected", UNSET))

        def _parse_address(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        address = _parse_address(d.pop("address", UNSET))

        def _parse_uevents(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        uevents = _parse_uevents(d.pop("uevents", UNSET))

        def _parse_resumes(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        resumes = _parse_resumes(d.pop("resumes", UNSET))

        def _parse_watches(data: object) -> None | ServiceWatchesType0 | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                watches_type_0 = ServiceWatchesType0.from_dict(data)

                return watches_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | ServiceWatchesType0 | Unset, data)

        watches = _parse_watches(d.pop("watches", UNSET))

        service = cls(
            running=running,
            since=since,
            error=error,
            status_error=status_error,
            last=last,
            linked=linked,
            why=why,
            connected=connected,
            address=address,
            uevents=uevents,
            resumes=resumes,
            watches=watches,
        )

        return service
