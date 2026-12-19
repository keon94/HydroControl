from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.cpu_freq import CpuFreq
    from ..models.fan_point import FanPoint
    from ..models.on_power import OnPower
    from ..models.settings_cpu_power_w_type_0 import SettingsCpuPowerWType0
    from ..models.settings_preset_active_type_0 import SettingsPresetActiveType0
    from ..models.settings_toggles_type_0 import SettingsTogglesType0
    from ..models.tool_use import ToolUse


T = TypeVar("T", bound="Settings")


@_attrs_define
class Settings:
    """What the user asked for: the saved profile's settings, or those a
    request gives (a key left out is a setting not given). The profile's
    stores (presets, fan and dock profiles) have routes of their own.

        Attributes:
            native_mode (None | str | Unset):
            cpu_power_system (bool | None | Unset):
            cpu_temp_limit_system (bool | None | Unset):
            gpu_power_system (bool | None | Unset):
            fan_curve_system (bool | None | Unset):
            cpu_freq_system (bool | None | Unset):
            cpu_tools_system (bool | None | Unset):
            gpu_tools_system (bool | None | Unset):
            cpu_power_w (None | SettingsCpuPowerWType0 | Unset):
            cpu_temp_offset_c (int | None | Unset):
            gpu_ctgp_offset (int | None | Unset):
            cpu_freq_mhz (CpuFreq | None | Unset):
            fan_curve_cpu (list[FanPoint] | None | Unset):
            fan_curve_gpu (list[FanPoint] | None | Unset):
            cpu_tools (list[ToolUse] | None | Unset):
            gpu_tools (list[ToolUse] | None | Unset):
            fan_boost (bool | None | Unset):
            charge_profile (None | str | Unset):
            charge_threshold (int | None | Unset):
            toggles (None | SettingsTogglesType0 | Unset):
            numlock_default (bool | None | Unset):
            capslock_default (bool | None | Unset):
            battery_lighting (None | str | Unset):
            power_saver (None | str | Unset):
            lightbar_mode (None | str | Unset):
            lightbar_color (None | str | Unset):
            lightbar_brightness (int | None | Unset):
            lightbar_speed (int | None | Unset):
            kb_brightness (int | None | Unset):
            preset (None | str | Unset):
            preset_active (None | SettingsPresetActiveType0 | Unset):
            preset_on_power (None | OnPower | Unset):
            power_source_seen (None | str | Unset):
            fan_profile (None | str | Unset):
            dock_profile (None | str | Unset):
            monitor_ec_ms (int | None | Unset):
            monitor_kernel_ms (int | None | Unset):
            charge_ema_samples (int | None | Unset):
    """

    native_mode: None | str | Unset = UNSET
    cpu_power_system: bool | None | Unset = UNSET
    cpu_temp_limit_system: bool | None | Unset = UNSET
    gpu_power_system: bool | None | Unset = UNSET
    fan_curve_system: bool | None | Unset = UNSET
    cpu_freq_system: bool | None | Unset = UNSET
    cpu_tools_system: bool | None | Unset = UNSET
    gpu_tools_system: bool | None | Unset = UNSET
    cpu_power_w: None | SettingsCpuPowerWType0 | Unset = UNSET
    cpu_temp_offset_c: int | None | Unset = UNSET
    gpu_ctgp_offset: int | None | Unset = UNSET
    cpu_freq_mhz: CpuFreq | None | Unset = UNSET
    fan_curve_cpu: list[FanPoint] | None | Unset = UNSET
    fan_curve_gpu: list[FanPoint] | None | Unset = UNSET
    cpu_tools: list[ToolUse] | None | Unset = UNSET
    gpu_tools: list[ToolUse] | None | Unset = UNSET
    fan_boost: bool | None | Unset = UNSET
    charge_profile: None | str | Unset = UNSET
    charge_threshold: int | None | Unset = UNSET
    toggles: None | SettingsTogglesType0 | Unset = UNSET
    numlock_default: bool | None | Unset = UNSET
    capslock_default: bool | None | Unset = UNSET
    battery_lighting: None | str | Unset = UNSET
    power_saver: None | str | Unset = UNSET
    lightbar_mode: None | str | Unset = UNSET
    lightbar_color: None | str | Unset = UNSET
    lightbar_brightness: int | None | Unset = UNSET
    lightbar_speed: int | None | Unset = UNSET
    kb_brightness: int | None | Unset = UNSET
    preset: None | str | Unset = UNSET
    preset_active: None | SettingsPresetActiveType0 | Unset = UNSET
    preset_on_power: None | OnPower | Unset = UNSET
    power_source_seen: None | str | Unset = UNSET
    fan_profile: None | str | Unset = UNSET
    dock_profile: None | str | Unset = UNSET
    monitor_ec_ms: int | None | Unset = UNSET
    monitor_kernel_ms: int | None | Unset = UNSET
    charge_ema_samples: int | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.cpu_freq import CpuFreq
        from ..models.on_power import OnPower
        from ..models.settings_cpu_power_w_type_0 import SettingsCpuPowerWType0
        from ..models.settings_preset_active_type_0 import SettingsPresetActiveType0
        from ..models.settings_toggles_type_0 import SettingsTogglesType0

        native_mode: None | str | Unset
        if isinstance(self.native_mode, Unset):
            native_mode = UNSET
        else:
            native_mode = self.native_mode

        cpu_power_system: bool | None | Unset
        if isinstance(self.cpu_power_system, Unset):
            cpu_power_system = UNSET
        else:
            cpu_power_system = self.cpu_power_system

        cpu_temp_limit_system: bool | None | Unset
        if isinstance(self.cpu_temp_limit_system, Unset):
            cpu_temp_limit_system = UNSET
        else:
            cpu_temp_limit_system = self.cpu_temp_limit_system

        gpu_power_system: bool | None | Unset
        if isinstance(self.gpu_power_system, Unset):
            gpu_power_system = UNSET
        else:
            gpu_power_system = self.gpu_power_system

        fan_curve_system: bool | None | Unset
        if isinstance(self.fan_curve_system, Unset):
            fan_curve_system = UNSET
        else:
            fan_curve_system = self.fan_curve_system

        cpu_freq_system: bool | None | Unset
        if isinstance(self.cpu_freq_system, Unset):
            cpu_freq_system = UNSET
        else:
            cpu_freq_system = self.cpu_freq_system

        cpu_tools_system: bool | None | Unset
        if isinstance(self.cpu_tools_system, Unset):
            cpu_tools_system = UNSET
        else:
            cpu_tools_system = self.cpu_tools_system

        gpu_tools_system: bool | None | Unset
        if isinstance(self.gpu_tools_system, Unset):
            gpu_tools_system = UNSET
        else:
            gpu_tools_system = self.gpu_tools_system

        cpu_power_w: dict[str, Any] | None | Unset
        if isinstance(self.cpu_power_w, Unset):
            cpu_power_w = UNSET
        elif isinstance(self.cpu_power_w, SettingsCpuPowerWType0):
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

        cpu_tools: list[dict[str, Any]] | None | Unset
        if isinstance(self.cpu_tools, Unset):
            cpu_tools = UNSET
        elif isinstance(self.cpu_tools, list):
            cpu_tools = []
            for cpu_tools_type_0_item_data in self.cpu_tools:
                cpu_tools_type_0_item = cpu_tools_type_0_item_data.to_dict()
                cpu_tools.append(cpu_tools_type_0_item)

        else:
            cpu_tools = self.cpu_tools

        gpu_tools: list[dict[str, Any]] | None | Unset
        if isinstance(self.gpu_tools, Unset):
            gpu_tools = UNSET
        elif isinstance(self.gpu_tools, list):
            gpu_tools = []
            for gpu_tools_type_0_item_data in self.gpu_tools:
                gpu_tools_type_0_item = gpu_tools_type_0_item_data.to_dict()
                gpu_tools.append(gpu_tools_type_0_item)

        else:
            gpu_tools = self.gpu_tools

        fan_boost: bool | None | Unset
        if isinstance(self.fan_boost, Unset):
            fan_boost = UNSET
        else:
            fan_boost = self.fan_boost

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
        elif isinstance(self.toggles, SettingsTogglesType0):
            toggles = self.toggles.to_dict()
        else:
            toggles = self.toggles

        numlock_default: bool | None | Unset
        if isinstance(self.numlock_default, Unset):
            numlock_default = UNSET
        else:
            numlock_default = self.numlock_default

        capslock_default: bool | None | Unset
        if isinstance(self.capslock_default, Unset):
            capslock_default = UNSET
        else:
            capslock_default = self.capslock_default

        battery_lighting: None | str | Unset
        if isinstance(self.battery_lighting, Unset):
            battery_lighting = UNSET
        else:
            battery_lighting = self.battery_lighting

        power_saver: None | str | Unset
        if isinstance(self.power_saver, Unset):
            power_saver = UNSET
        else:
            power_saver = self.power_saver

        lightbar_mode: None | str | Unset
        if isinstance(self.lightbar_mode, Unset):
            lightbar_mode = UNSET
        else:
            lightbar_mode = self.lightbar_mode

        lightbar_color: None | str | Unset
        if isinstance(self.lightbar_color, Unset):
            lightbar_color = UNSET
        else:
            lightbar_color = self.lightbar_color

        lightbar_brightness: int | None | Unset
        if isinstance(self.lightbar_brightness, Unset):
            lightbar_brightness = UNSET
        else:
            lightbar_brightness = self.lightbar_brightness

        lightbar_speed: int | None | Unset
        if isinstance(self.lightbar_speed, Unset):
            lightbar_speed = UNSET
        else:
            lightbar_speed = self.lightbar_speed

        kb_brightness: int | None | Unset
        if isinstance(self.kb_brightness, Unset):
            kb_brightness = UNSET
        else:
            kb_brightness = self.kb_brightness

        preset: None | str | Unset
        if isinstance(self.preset, Unset):
            preset = UNSET
        else:
            preset = self.preset

        preset_active: dict[str, Any] | None | Unset
        if isinstance(self.preset_active, Unset):
            preset_active = UNSET
        elif isinstance(self.preset_active, SettingsPresetActiveType0):
            preset_active = self.preset_active.to_dict()
        else:
            preset_active = self.preset_active

        preset_on_power: dict[str, Any] | None | Unset
        if isinstance(self.preset_on_power, Unset):
            preset_on_power = UNSET
        elif isinstance(self.preset_on_power, OnPower):
            preset_on_power = self.preset_on_power.to_dict()
        else:
            preset_on_power = self.preset_on_power

        power_source_seen: None | str | Unset
        if isinstance(self.power_source_seen, Unset):
            power_source_seen = UNSET
        else:
            power_source_seen = self.power_source_seen

        fan_profile: None | str | Unset
        if isinstance(self.fan_profile, Unset):
            fan_profile = UNSET
        else:
            fan_profile = self.fan_profile

        dock_profile: None | str | Unset
        if isinstance(self.dock_profile, Unset):
            dock_profile = UNSET
        else:
            dock_profile = self.dock_profile

        monitor_ec_ms: int | None | Unset
        if isinstance(self.monitor_ec_ms, Unset):
            monitor_ec_ms = UNSET
        else:
            monitor_ec_ms = self.monitor_ec_ms

        monitor_kernel_ms: int | None | Unset
        if isinstance(self.monitor_kernel_ms, Unset):
            monitor_kernel_ms = UNSET
        else:
            monitor_kernel_ms = self.monitor_kernel_ms

        charge_ema_samples: int | None | Unset
        if isinstance(self.charge_ema_samples, Unset):
            charge_ema_samples = UNSET
        else:
            charge_ema_samples = self.charge_ema_samples

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if native_mode is not UNSET:
            field_dict["native_mode"] = native_mode
        if cpu_power_system is not UNSET:
            field_dict["cpu_power_system"] = cpu_power_system
        if cpu_temp_limit_system is not UNSET:
            field_dict["cpu_temp_limit_system"] = cpu_temp_limit_system
        if gpu_power_system is not UNSET:
            field_dict["gpu_power_system"] = gpu_power_system
        if fan_curve_system is not UNSET:
            field_dict["fan_curve_system"] = fan_curve_system
        if cpu_freq_system is not UNSET:
            field_dict["cpu_freq_system"] = cpu_freq_system
        if cpu_tools_system is not UNSET:
            field_dict["cpu_tools_system"] = cpu_tools_system
        if gpu_tools_system is not UNSET:
            field_dict["gpu_tools_system"] = gpu_tools_system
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
        if cpu_tools is not UNSET:
            field_dict["cpu_tools"] = cpu_tools
        if gpu_tools is not UNSET:
            field_dict["gpu_tools"] = gpu_tools
        if fan_boost is not UNSET:
            field_dict["fan_boost"] = fan_boost
        if charge_profile is not UNSET:
            field_dict["charge_profile"] = charge_profile
        if charge_threshold is not UNSET:
            field_dict["charge_threshold"] = charge_threshold
        if toggles is not UNSET:
            field_dict["toggles"] = toggles
        if numlock_default is not UNSET:
            field_dict["numlock_default"] = numlock_default
        if capslock_default is not UNSET:
            field_dict["capslock_default"] = capslock_default
        if battery_lighting is not UNSET:
            field_dict["battery_lighting"] = battery_lighting
        if power_saver is not UNSET:
            field_dict["power_saver"] = power_saver
        if lightbar_mode is not UNSET:
            field_dict["lightbar_mode"] = lightbar_mode
        if lightbar_color is not UNSET:
            field_dict["lightbar_color"] = lightbar_color
        if lightbar_brightness is not UNSET:
            field_dict["lightbar_brightness"] = lightbar_brightness
        if lightbar_speed is not UNSET:
            field_dict["lightbar_speed"] = lightbar_speed
        if kb_brightness is not UNSET:
            field_dict["kb_brightness"] = kb_brightness
        if preset is not UNSET:
            field_dict["preset"] = preset
        if preset_active is not UNSET:
            field_dict["preset_active"] = preset_active
        if preset_on_power is not UNSET:
            field_dict["preset_on_power"] = preset_on_power
        if power_source_seen is not UNSET:
            field_dict["power_source_seen"] = power_source_seen
        if fan_profile is not UNSET:
            field_dict["fan_profile"] = fan_profile
        if dock_profile is not UNSET:
            field_dict["dock_profile"] = dock_profile
        if monitor_ec_ms is not UNSET:
            field_dict["monitor_ec_ms"] = monitor_ec_ms
        if monitor_kernel_ms is not UNSET:
            field_dict["monitor_kernel_ms"] = monitor_kernel_ms
        if charge_ema_samples is not UNSET:
            field_dict["charge_ema_samples"] = charge_ema_samples

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.cpu_freq import CpuFreq
        from ..models.fan_point import FanPoint
        from ..models.on_power import OnPower
        from ..models.settings_cpu_power_w_type_0 import SettingsCpuPowerWType0
        from ..models.settings_preset_active_type_0 import SettingsPresetActiveType0
        from ..models.settings_toggles_type_0 import SettingsTogglesType0
        from ..models.tool_use import ToolUse

        d = dict(src_dict)

        def _parse_native_mode(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        native_mode = _parse_native_mode(d.pop("native_mode", UNSET))

        def _parse_cpu_power_system(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        cpu_power_system = _parse_cpu_power_system(d.pop("cpu_power_system", UNSET))

        def _parse_cpu_temp_limit_system(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        cpu_temp_limit_system = _parse_cpu_temp_limit_system(
            d.pop("cpu_temp_limit_system", UNSET)
        )

        def _parse_gpu_power_system(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        gpu_power_system = _parse_gpu_power_system(d.pop("gpu_power_system", UNSET))

        def _parse_fan_curve_system(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        fan_curve_system = _parse_fan_curve_system(d.pop("fan_curve_system", UNSET))

        def _parse_cpu_freq_system(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        cpu_freq_system = _parse_cpu_freq_system(d.pop("cpu_freq_system", UNSET))

        def _parse_cpu_tools_system(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        cpu_tools_system = _parse_cpu_tools_system(d.pop("cpu_tools_system", UNSET))

        def _parse_gpu_tools_system(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        gpu_tools_system = _parse_gpu_tools_system(d.pop("gpu_tools_system", UNSET))

        def _parse_cpu_power_w(data: object) -> None | SettingsCpuPowerWType0 | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                cpu_power_w_type_0 = SettingsCpuPowerWType0.from_dict(data)

                return cpu_power_w_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | SettingsCpuPowerWType0 | Unset, data)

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

        def _parse_cpu_tools(data: object) -> list[ToolUse] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                cpu_tools_type_0 = []
                _cpu_tools_type_0 = data
                for cpu_tools_type_0_item_data in _cpu_tools_type_0:
                    cpu_tools_type_0_item = ToolUse.from_dict(
                        cpu_tools_type_0_item_data
                    )

                    cpu_tools_type_0.append(cpu_tools_type_0_item)

                return cpu_tools_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[ToolUse] | None | Unset, data)

        cpu_tools = _parse_cpu_tools(d.pop("cpu_tools", UNSET))

        def _parse_gpu_tools(data: object) -> list[ToolUse] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                gpu_tools_type_0 = []
                _gpu_tools_type_0 = data
                for gpu_tools_type_0_item_data in _gpu_tools_type_0:
                    gpu_tools_type_0_item = ToolUse.from_dict(
                        gpu_tools_type_0_item_data
                    )

                    gpu_tools_type_0.append(gpu_tools_type_0_item)

                return gpu_tools_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[ToolUse] | None | Unset, data)

        gpu_tools = _parse_gpu_tools(d.pop("gpu_tools", UNSET))

        def _parse_fan_boost(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        fan_boost = _parse_fan_boost(d.pop("fan_boost", UNSET))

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

        def _parse_toggles(data: object) -> None | SettingsTogglesType0 | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                toggles_type_0 = SettingsTogglesType0.from_dict(data)

                return toggles_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | SettingsTogglesType0 | Unset, data)

        toggles = _parse_toggles(d.pop("toggles", UNSET))

        def _parse_numlock_default(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        numlock_default = _parse_numlock_default(d.pop("numlock_default", UNSET))

        def _parse_capslock_default(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        capslock_default = _parse_capslock_default(d.pop("capslock_default", UNSET))

        def _parse_battery_lighting(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        battery_lighting = _parse_battery_lighting(d.pop("battery_lighting", UNSET))

        def _parse_power_saver(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        power_saver = _parse_power_saver(d.pop("power_saver", UNSET))

        def _parse_lightbar_mode(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        lightbar_mode = _parse_lightbar_mode(d.pop("lightbar_mode", UNSET))

        def _parse_lightbar_color(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        lightbar_color = _parse_lightbar_color(d.pop("lightbar_color", UNSET))

        def _parse_lightbar_brightness(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        lightbar_brightness = _parse_lightbar_brightness(
            d.pop("lightbar_brightness", UNSET)
        )

        def _parse_lightbar_speed(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        lightbar_speed = _parse_lightbar_speed(d.pop("lightbar_speed", UNSET))

        def _parse_kb_brightness(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        kb_brightness = _parse_kb_brightness(d.pop("kb_brightness", UNSET))

        def _parse_preset(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        preset = _parse_preset(d.pop("preset", UNSET))

        def _parse_preset_active(
            data: object,
        ) -> None | SettingsPresetActiveType0 | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                preset_active_type_0 = SettingsPresetActiveType0.from_dict(data)

                return preset_active_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | SettingsPresetActiveType0 | Unset, data)

        preset_active = _parse_preset_active(d.pop("preset_active", UNSET))

        def _parse_preset_on_power(data: object) -> None | OnPower | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                preset_on_power_type_0 = OnPower.from_dict(data)

                return preset_on_power_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | OnPower | Unset, data)

        preset_on_power = _parse_preset_on_power(d.pop("preset_on_power", UNSET))

        def _parse_power_source_seen(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        power_source_seen = _parse_power_source_seen(d.pop("power_source_seen", UNSET))

        def _parse_fan_profile(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        fan_profile = _parse_fan_profile(d.pop("fan_profile", UNSET))

        def _parse_dock_profile(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        dock_profile = _parse_dock_profile(d.pop("dock_profile", UNSET))

        def _parse_monitor_ec_ms(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        monitor_ec_ms = _parse_monitor_ec_ms(d.pop("monitor_ec_ms", UNSET))

        def _parse_monitor_kernel_ms(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        monitor_kernel_ms = _parse_monitor_kernel_ms(d.pop("monitor_kernel_ms", UNSET))

        def _parse_charge_ema_samples(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        charge_ema_samples = _parse_charge_ema_samples(
            d.pop("charge_ema_samples", UNSET)
        )

        settings = cls(
            native_mode=native_mode,
            cpu_power_system=cpu_power_system,
            cpu_temp_limit_system=cpu_temp_limit_system,
            gpu_power_system=gpu_power_system,
            fan_curve_system=fan_curve_system,
            cpu_freq_system=cpu_freq_system,
            cpu_tools_system=cpu_tools_system,
            gpu_tools_system=gpu_tools_system,
            cpu_power_w=cpu_power_w,
            cpu_temp_offset_c=cpu_temp_offset_c,
            gpu_ctgp_offset=gpu_ctgp_offset,
            cpu_freq_mhz=cpu_freq_mhz,
            fan_curve_cpu=fan_curve_cpu,
            fan_curve_gpu=fan_curve_gpu,
            cpu_tools=cpu_tools,
            gpu_tools=gpu_tools,
            fan_boost=fan_boost,
            charge_profile=charge_profile,
            charge_threshold=charge_threshold,
            toggles=toggles,
            numlock_default=numlock_default,
            capslock_default=capslock_default,
            battery_lighting=battery_lighting,
            power_saver=power_saver,
            lightbar_mode=lightbar_mode,
            lightbar_color=lightbar_color,
            lightbar_brightness=lightbar_brightness,
            lightbar_speed=lightbar_speed,
            kb_brightness=kb_brightness,
            preset=preset,
            preset_active=preset_active,
            preset_on_power=preset_on_power,
            power_source_seen=power_source_seen,
            fan_profile=fan_profile,
            dock_profile=dock_profile,
            monitor_ec_ms=monitor_ec_ms,
            monitor_kernel_ms=monitor_kernel_ms,
            charge_ema_samples=charge_ema_samples,
        )

        return settings
