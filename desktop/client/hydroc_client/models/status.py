from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.charge_mode import ChargeMode
    from ..models.device import Device
    from ..models.machine_summary import MachineSummary
    from ..models.model_summary import ModelSummary
    from ..models.toggle_info import ToggleInfo


T = TypeVar("T", bound="Status")


@_attrs_define
class Status:
    """What is there: the driver, the readers, the machine.

    Attributes:
        driver_loaded (bool):
        hwmon (bool):
        battery (bool):
        ec_available (bool):
        device (Device): What this runs on, as the firmware says; None where it doesn't.
        machine (MachineSummary): Who this is, what it can do and from where (a capability's source:
            "config", "driver", "kernel"), and why it can't do the rest.
        model (ModelSummary): The machine as the page's banners read it.
        charge_modes (list[ChargeMode]):
        toggles (list[ToggleInfo]):
        ec_error (None | str | Unset):
    """

    driver_loaded: bool
    hwmon: bool
    battery: bool
    ec_available: bool
    device: Device
    machine: MachineSummary
    model: ModelSummary
    charge_modes: list[ChargeMode]
    toggles: list[ToggleInfo]
    ec_error: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        driver_loaded = self.driver_loaded

        hwmon = self.hwmon

        battery = self.battery

        ec_available = self.ec_available

        device = self.device.to_dict()

        machine = self.machine.to_dict()

        model = self.model.to_dict()

        charge_modes = []
        for charge_modes_item_data in self.charge_modes:
            charge_modes_item = charge_modes_item_data.to_dict()
            charge_modes.append(charge_modes_item)

        toggles = []
        for toggles_item_data in self.toggles:
            toggles_item = toggles_item_data.to_dict()
            toggles.append(toggles_item)

        ec_error: None | str | Unset
        if isinstance(self.ec_error, Unset):
            ec_error = UNSET
        else:
            ec_error = self.ec_error

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "driver_loaded": driver_loaded,
                "hwmon": hwmon,
                "battery": battery,
                "ec_available": ec_available,
                "device": device,
                "machine": machine,
                "model": model,
                "charge_modes": charge_modes,
                "toggles": toggles,
            }
        )
        if ec_error is not UNSET:
            field_dict["ec_error"] = ec_error

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.charge_mode import ChargeMode
        from ..models.device import Device
        from ..models.machine_summary import MachineSummary
        from ..models.model_summary import ModelSummary
        from ..models.toggle_info import ToggleInfo

        d = dict(src_dict)
        driver_loaded = d.pop("driver_loaded")

        hwmon = d.pop("hwmon")

        battery = d.pop("battery")

        ec_available = d.pop("ec_available")

        device = Device.from_dict(d.pop("device"))

        machine = MachineSummary.from_dict(d.pop("machine"))

        model = ModelSummary.from_dict(d.pop("model"))

        charge_modes = []
        _charge_modes = d.pop("charge_modes")
        for charge_modes_item_data in _charge_modes:
            charge_modes_item = ChargeMode.from_dict(charge_modes_item_data)

            charge_modes.append(charge_modes_item)

        toggles = []
        _toggles = d.pop("toggles")
        for toggles_item_data in _toggles:
            toggles_item = ToggleInfo.from_dict(toggles_item_data)

            toggles.append(toggles_item)

        def _parse_ec_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        ec_error = _parse_ec_error(d.pop("ec_error", UNSET))

        status = cls(
            driver_loaded=driver_loaded,
            hwmon=hwmon,
            battery=battery,
            ec_available=ec_available,
            device=device,
            machine=machine,
            model=model,
            charge_modes=charge_modes,
            toggles=toggles,
            ec_error=ec_error,
        )

        return status
