from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.cpu_freq import CpuFreq
    from ..models.fan_point import FanPoint
    from ..models.state_cpu_power_w_type_0 import StateCpuPowerWType0
    from ..models.state_toggles_type_0 import StateTogglesType0


T = TypeVar("T", bound="State")


@_attrs_define
class State:
    """What the hardware holds. A key is there only when the machine has the
    setting; None when it has it but it couldn't be read, or it's the
    firmware's own.

        Attributes:
            charge_profile (None | str | Unset):
            charge_threshold (int | None | Unset):
            toggles (None | StateTogglesType0 | Unset):
            gpu_mode (None | str | Unset):
            gpu_mode_supported (bool | None | Unset):
            gpu_reboot_pending (bool | None | Unset):
            native_mode (None | str | Unset):
            fan_boost (bool | None | Unset):
            cpu_power_w (None | StateCpuPowerWType0 | Unset):
            cpu_temp_offset_c (int | None | Unset):
            gpu_ctgp_offset (int | None | Unset):
            cpu_freq_mhz (CpuFreq | None | Unset):
            fan_curve_cpu (list[FanPoint] | None | Unset):
            fan_curve_gpu (list[FanPoint] | None | Unset):
    """

    charge_profile: None | str | Unset = UNSET
    charge_threshold: int | None | Unset = UNSET
    toggles: None | StateTogglesType0 | Unset = UNSET
    gpu_mode: None | str | Unset = UNSET
    gpu_mode_supported: bool | None | Unset = UNSET
    gpu_reboot_pending: bool | None | Unset = UNSET
    native_mode: None | str | Unset = UNSET
    fan_boost: bool | None | Unset = UNSET
    cpu_power_w: None | StateCpuPowerWType0 | Unset = UNSET
    cpu_temp_offset_c: int | None | Unset = UNSET
    gpu_ctgp_offset: int | None | Unset = UNSET
    cpu_freq_mhz: CpuFreq | None | Unset = UNSET
    fan_curve_cpu: list[FanPoint] | None | Unset = UNSET
    fan_curve_gpu: list[FanPoint] | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.cpu_freq import CpuFreq
        from ..models.state_cpu_power_w_type_0 import StateCpuPowerWType0
        from ..models.state_toggles_type_0 import StateTogglesType0

        charge_profile: None | str | Unset
        if isinstance(self.charge_profile, Unset):
            charge_profile = UNSET
        else:
            charge_profile = self.charge_profile

        charge_threshold: int | None | Unset
        if isinstance(self.charge_threshold, Unset):
            charge_threshold = UNSET
        else:
            charge_threshold = self.charge_threshold

        toggles: dict[str, Any] | None | Unset
        if isinstance(self.toggles, Unset):
            toggles = UNSET
        elif isinstance(self.toggles, StateTogglesType0):
            toggles = self.toggles.to_dict()
        else:
            toggles = self.toggles

        gpu_mode: None | str | Unset
        if isinstance(self.gpu_mode, Unset):
            gpu_mode = UNSET
        else:
            gpu_mode = self.gpu_mode

        gpu_mode_supported: bool | None | Unset
        if isinstance(self.gpu_mode_supported, Unset):
            gpu_mode_supported = UNSET
        else:
            gpu_mode_supported = self.gpu_mode_supported

        gpu_reboot_pending: bool | None | Unset
        if isinstance(self.gpu_reboot_pending, Unset):
            gpu_reboot_pending = UNSET
        else:
            gpu_reboot_pending = self.gpu_reboot_pending

        native_mode: None | str | Unset
        if isinstance(self.native_mode, Unset):
            native_mode = UNSET
        else:
            native_mode = self.native_mode

        fan_boost: bool | None | Unset
        if isinstance(self.fan_boost, Unset):
            fan_boost = UNSET
        else:
            fan_boost = self.fan_boost

        cpu_power_w: dict[str, Any] | None | Unset
        if isinstance(self.cpu_power_w, Unset):
            cpu_power_w = UNSET
        elif isinstance(self.cpu_power_w, StateCpuPowerWType0):
            cpu_power_w = self.cpu_power_w.to_dict()
        else:
            cpu_power_w = self.cpu_power_w

        cpu_temp_offset_c: int | None | Unset
        if isinstance(self.cpu_temp_offset_c, Unset):
            cpu_temp_offset_c = UNSET
        else:
            cpu_temp_offset_c = self.cpu_temp_offset_c

        gpu_ctgp_offset: int | None | Unset
        if isinstance(self.gpu_ctgp_offset, Unset):
            gpu_ctgp_offset = UNSET
        else:
            gpu_ctgp_offset = self.gpu_ctgp_offset

        cpu_freq_mhz: dict[str, Any] | None | Unset
        if isinstance(self.cpu_freq_mhz, Unset):
            cpu_freq_mhz = UNSET
        elif isinstance(self.cpu_freq_mhz, CpuFreq):
            cpu_freq_mhz = self.cpu_freq_mhz.to_dict()
        else:
            cpu_freq_mhz = self.cpu_freq_mhz

        fan_curve_cpu: list[dict[str, Any]] | None | Unset
        if isinstance(self.fan_curve_cpu, Unset):
            fan_curve_cpu = UNSET
        elif isinstance(self.fan_curve_cpu, list):
            fan_curve_cpu = []
            for fan_curve_cpu_type_0_item_data in self.fan_curve_cpu:
                fan_curve_cpu_type_0_item = fan_curve_cpu_type_0_item_data.to_dict()
                fan_curve_cpu.append(fan_curve_cpu_type_0_item)

        else:
            fan_curve_cpu = self.fan_curve_cpu

        fan_curve_gpu: list[dict[str, Any]] | None | Unset
        if isinstance(self.fan_curve_gpu, Unset):
            fan_curve_gpu = UNSET
        elif isinstance(self.fan_curve_gpu, list):
            fan_curve_gpu = []
            for fan_curve_gpu_type_0_item_data in self.fan_curve_gpu:
                fan_curve_gpu_type_0_item = fan_curve_gpu_type_0_item_data.to_dict()
                fan_curve_gpu.append(fan_curve_gpu_type_0_item)

        else:
            fan_curve_gpu = self.fan_curve_gpu

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if charge_profile is not UNSET:
            field_dict["charge_profile"] = charge_profile
        if charge_threshold is not UNSET:
            field_dict["charge_threshold"] = charge_threshold
        if toggles is not UNSET:
            field_dict["toggles"] = toggles
        if gpu_mode is not UNSET:
            field_dict["gpu_mode"] = gpu_mode
        if gpu_mode_supported is not UNSET:
            field_dict["gpu_mode_supported"] = gpu_mode_supported
        if gpu_reboot_pending is not UNSET:
            field_dict["gpu_reboot_pending"] = gpu_reboot_pending
        if native_mode is not UNSET:
            field_dict["native_mode"] = native_mode
        if fan_boost is not UNSET:
            field_dict["fan_boost"] = fan_boost
        if cpu_power_w is not UNSET:
            field_dict["cpu_power_w"] = cpu_power_w
        if cpu_temp_offset_c is not UNSET:
            field_dict["cpu_temp_offset_c"] = cpu_temp_offset_c
        if gpu_ctgp_offset is not UNSET:
            field_dict["gpu_ctgp_offset"] = gpu_ctgp_offset
        if cpu_freq_mhz is not UNSET:
            field_dict["cpu_freq_mhz"] = cpu_freq_mhz
        if fan_curve_cpu is not UNSET:
            field_dict["fan_curve_cpu"] = fan_curve_cpu
        if fan_curve_gpu is not UNSET:
            field_dict["fan_curve_gpu"] = fan_curve_gpu

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.cpu_freq import CpuFreq
        from ..models.fan_point import FanPoint
        from ..models.state_cpu_power_w_type_0 import StateCpuPowerWType0
        from ..models.state_toggles_type_0 import StateTogglesType0

        d = dict(src_dict)

        def _parse_charge_profile(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        charge_profile = _parse_charge_profile(d.pop("charge_profile", UNSET))

        def _parse_charge_threshold(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        charge_threshold = _parse_charge_threshold(d.pop("charge_threshold", UNSET))

        def _parse_toggles(data: object) -> None | StateTogglesType0 | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                toggles_type_0 = StateTogglesType0.from_dict(data)

                return toggles_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | StateTogglesType0 | Unset, data)

        toggles = _parse_toggles(d.pop("toggles", UNSET))

        def _parse_gpu_mode(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        gpu_mode = _parse_gpu_mode(d.pop("gpu_mode", UNSET))

        def _parse_gpu_mode_supported(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        gpu_mode_supported = _parse_gpu_mode_supported(
            d.pop("gpu_mode_supported", UNSET)
        )

        def _parse_gpu_reboot_pending(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        gpu_reboot_pending = _parse_gpu_reboot_pending(
            d.pop("gpu_reboot_pending", UNSET)
        )

        def _parse_native_mode(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        native_mode = _parse_native_mode(d.pop("native_mode", UNSET))

        def _parse_fan_boost(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        fan_boost = _parse_fan_boost(d.pop("fan_boost", UNSET))

        def _parse_cpu_power_w(data: object) -> None | StateCpuPowerWType0 | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                cpu_power_w_type_0 = StateCpuPowerWType0.from_dict(data)

                return cpu_power_w_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | StateCpuPowerWType0 | Unset, data)

        cpu_power_w = _parse_cpu_power_w(d.pop("cpu_power_w", UNSET))

        def _parse_cpu_temp_offset_c(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        cpu_temp_offset_c = _parse_cpu_temp_offset_c(d.pop("cpu_temp_offset_c", UNSET))

        def _parse_gpu_ctgp_offset(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        gpu_ctgp_offset = _parse_gpu_ctgp_offset(d.pop("gpu_ctgp_offset", UNSET))

        def _parse_cpu_freq_mhz(data: object) -> CpuFreq | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                cpu_freq_mhz_type_0 = CpuFreq.from_dict(data)

                return cpu_freq_mhz_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(CpuFreq | None | Unset, data)

        cpu_freq_mhz = _parse_cpu_freq_mhz(d.pop("cpu_freq_mhz", UNSET))

        def _parse_fan_curve_cpu(data: object) -> list[FanPoint] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                fan_curve_cpu_type_0 = []
                _fan_curve_cpu_type_0 = data
                for fan_curve_cpu_type_0_item_data in _fan_curve_cpu_type_0:
                    fan_curve_cpu_type_0_item = FanPoint.from_dict(
                        fan_curve_cpu_type_0_item_data
                    )

                    fan_curve_cpu_type_0.append(fan_curve_cpu_type_0_item)

                return fan_curve_cpu_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[FanPoint] | None | Unset, data)

        fan_curve_cpu = _parse_fan_curve_cpu(d.pop("fan_curve_cpu", UNSET))

        def _parse_fan_curve_gpu(data: object) -> list[FanPoint] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                fan_curve_gpu_type_0 = []
                _fan_curve_gpu_type_0 = data
                for fan_curve_gpu_type_0_item_data in _fan_curve_gpu_type_0:
                    fan_curve_gpu_type_0_item = FanPoint.from_dict(
                        fan_curve_gpu_type_0_item_data
                    )

                    fan_curve_gpu_type_0.append(fan_curve_gpu_type_0_item)

                return fan_curve_gpu_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[FanPoint] | None | Unset, data)

        fan_curve_gpu = _parse_fan_curve_gpu(d.pop("fan_curve_gpu", UNSET))

        state = cls(
            charge_profile=charge_profile,
            charge_threshold=charge_threshold,
            toggles=toggles,
            gpu_mode=gpu_mode,
            gpu_mode_supported=gpu_mode_supported,
            gpu_reboot_pending=gpu_reboot_pending,
            native_mode=native_mode,
            fan_boost=fan_boost,
            cpu_power_w=cpu_power_w,
            cpu_temp_offset_c=cpu_temp_offset_c,
            gpu_ctgp_offset=gpu_ctgp_offset,
            cpu_freq_mhz=cpu_freq_mhz,
            fan_curve_cpu=fan_curve_cpu,
            fan_curve_gpu=fan_curve_gpu,
        )

        return state
