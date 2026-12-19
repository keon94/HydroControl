from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.firmware import Firmware
    from ..models.machine_summary_capabilities import MachineSummaryCapabilities
    from ..models.machine_summary_unavailable import MachineSummaryUnavailable


T = TypeVar("T", bound="MachineSummary")


@_attrs_define
class MachineSummary:
    """Who this is, what it can do and from where (a capability's source:
    "config", "driver", "kernel"), and why it can't do the rest.

        Attributes:
            identified (bool):
            why (str):
            capabilities (MachineSummaryCapabilities):
            unavailable (MachineSummaryUnavailable):
            name (None | str | Unset):
            key (None | str | Unset):
            error (None | str | Unset):
            untested (None | str | Unset):
            firmware (Firmware | None | Unset):
    """

    identified: bool
    why: str
    capabilities: MachineSummaryCapabilities
    unavailable: MachineSummaryUnavailable
    name: None | str | Unset = UNSET
    key: None | str | Unset = UNSET
    error: None | str | Unset = UNSET
    untested: None | str | Unset = UNSET
    firmware: Firmware | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.firmware import Firmware

        identified = self.identified

        why = self.why

        capabilities = self.capabilities.to_dict()

        unavailable = self.unavailable.to_dict()

        name: None | str | Unset
        if isinstance(self.name, Unset):
            name = UNSET
        else:
            name = self.name

        key: None | str | Unset
        if isinstance(self.key, Unset):
            key = UNSET
        else:
            key = self.key

        error: None | str | Unset
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        untested: None | str | Unset
        if isinstance(self.untested, Unset):
            untested = UNSET
        else:
            untested = self.untested

        firmware: dict[str, Any] | None | Unset
        if isinstance(self.firmware, Unset):
            firmware = UNSET
        elif isinstance(self.firmware, Firmware):
            firmware = self.firmware.to_dict()
        else:
            firmware = self.firmware

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "identified": identified,
                "why": why,
                "capabilities": capabilities,
                "unavailable": unavailable,
            }
        )
        if name is not UNSET:
            field_dict["name"] = name
        if key is not UNSET:
            field_dict["key"] = key
        if error is not UNSET:
            field_dict["error"] = error
        if untested is not UNSET:
            field_dict["untested"] = untested
        if firmware is not UNSET:
            field_dict["firmware"] = firmware

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.firmware import Firmware
        from ..models.machine_summary_capabilities import MachineSummaryCapabilities
        from ..models.machine_summary_unavailable import MachineSummaryUnavailable

        d = dict(src_dict)
        identified = d.pop("identified")

        why = d.pop("why")

        capabilities = MachineSummaryCapabilities.from_dict(d.pop("capabilities"))

        unavailable = MachineSummaryUnavailable.from_dict(d.pop("unavailable"))

        def _parse_name(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        name = _parse_name(d.pop("name", UNSET))

        def _parse_key(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        key = _parse_key(d.pop("key", UNSET))

        def _parse_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error = _parse_error(d.pop("error", UNSET))

        def _parse_untested(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        untested = _parse_untested(d.pop("untested", UNSET))

        def _parse_firmware(data: object) -> Firmware | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                firmware_type_0 = Firmware.from_dict(data)

                return firmware_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(Firmware | None | Unset, data)

        firmware = _parse_firmware(d.pop("firmware", UNSET))

        machine_summary = cls(
            identified=identified,
            why=why,
            capabilities=capabilities,
            unavailable=unavailable,
            name=name,
            key=key,
            error=error,
            untested=untested,
            firmware=firmware,
        )

        return machine_summary
