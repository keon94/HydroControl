from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.cpu_freq import CpuFreq
    from ..models.preset_save_cpu_power_w_type_0 import PresetSaveCpuPowerWType0
    from ..models.preset_save_variants_type_0 import PresetSaveVariantsType0
    from ..models.tool_use import ToolUse


T = TypeVar("T", bound="PresetSave")


@_attrs_define
class PresetSave:
    """A preset saved: `id` to update one, else a new one named `name`.
    With `base`, these settings; without, what's in force. `variants`:
    settings for some coolings, by id; else for `cooling` if named.

        Attributes:
            cpu_power_w (None | PresetSaveCpuPowerWType0 | Unset):
            cpu_temp_offset_c (int | None | Unset):
            gpu_ctgp_offset (int | None | Unset):
            cpu_freq_mhz (CpuFreq | None | Unset):
            cpu_tools (list[ToolUse] | None | Unset):
            gpu_tools (list[ToolUse] | None | Unset):
            fan_profile (None | str | Unset):
            dock_profile (None | str | Unset):
            id (None | str | Unset):
            name (None | str | Unset):
            base (None | str | Unset):
            cooling (None | str | Unset):
            variants (None | PresetSaveVariantsType0 | Unset):
    """

    cpu_power_w: None | PresetSaveCpuPowerWType0 | Unset = UNSET
    cpu_temp_offset_c: int | None | Unset = UNSET
    gpu_ctgp_offset: int | None | Unset = UNSET
    cpu_freq_mhz: CpuFreq | None | Unset = UNSET
    cpu_tools: list[ToolUse] | None | Unset = UNSET
    gpu_tools: list[ToolUse] | None | Unset = UNSET
    fan_profile: None | str | Unset = UNSET
    dock_profile: None | str | Unset = UNSET
    id: None | str | Unset = UNSET
    name: None | str | Unset = UNSET
    base: None | str | Unset = UNSET
    cooling: None | str | Unset = UNSET
    variants: None | PresetSaveVariantsType0 | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.cpu_freq import CpuFreq
        from ..models.preset_save_cpu_power_w_type_0 import PresetSaveCpuPowerWType0
        from ..models.preset_save_variants_type_0 import PresetSaveVariantsType0

        cpu_power_w: dict[str, Any] | None | Unset
        if isinstance(self.cpu_power_w, Unset):
            cpu_power_w = UNSET
        elif isinstance(self.cpu_power_w, PresetSaveCpuPowerWType0):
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

        id: None | str | Unset
        if isinstance(self.id, Unset):
            id = UNSET
        else:
            id = self.id

        name: None | str | Unset
        if isinstance(self.name, Unset):
            name = UNSET
        else:
            name = self.name

        base: None | str | Unset
        if isinstance(self.base, Unset):
            base = UNSET
        else:
            base = self.base

        cooling: None | str | Unset
        if isinstance(self.cooling, Unset):
            cooling = UNSET
        else:
            cooling = self.cooling

        variants: dict[str, Any] | None | Unset
        if isinstance(self.variants, Unset):
            variants = UNSET
        elif isinstance(self.variants, PresetSaveVariantsType0):
            variants = self.variants.to_dict()
        else:
            variants = self.variants

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if cpu_power_w is not UNSET:
            field_dict["cpu_power_w"] = cpu_power_w
        if cpu_temp_offset_c is not UNSET:
            field_dict["cpu_temp_offset_c"] = cpu_temp_offset_c
        if gpu_ctgp_offset is not UNSET:
            field_dict["gpu_ctgp_offset"] = gpu_ctgp_offset
        if cpu_freq_mhz is not UNSET:
            field_dict["cpu_freq_mhz"] = cpu_freq_mhz
        if cpu_tools is not UNSET:
            field_dict["cpu_tools"] = cpu_tools
        if gpu_tools is not UNSET:
            field_dict["gpu_tools"] = gpu_tools
        if fan_profile is not UNSET:
            field_dict["fan_profile"] = fan_profile
        if dock_profile is not UNSET:
            field_dict["dock_profile"] = dock_profile
        if id is not UNSET:
            field_dict["id"] = id
        if name is not UNSET:
            field_dict["name"] = name
        if base is not UNSET:
            field_dict["base"] = base
        if cooling is not UNSET:
            field_dict["cooling"] = cooling
        if variants is not UNSET:
            field_dict["variants"] = variants

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.cpu_freq import CpuFreq
        from ..models.preset_save_cpu_power_w_type_0 import PresetSaveCpuPowerWType0
        from ..models.preset_save_variants_type_0 import PresetSaveVariantsType0
        from ..models.tool_use import ToolUse

        d = dict(src_dict)

        def _parse_cpu_power_w(data: object) -> None | PresetSaveCpuPowerWType0 | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                cpu_power_w_type_0 = PresetSaveCpuPowerWType0.from_dict(data)

                return cpu_power_w_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | PresetSaveCpuPowerWType0 | Unset, data)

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

        def _parse_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        id = _parse_id(d.pop("id", UNSET))

        def _parse_name(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        name = _parse_name(d.pop("name", UNSET))

        def _parse_base(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        base = _parse_base(d.pop("base", UNSET))

        def _parse_cooling(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        cooling = _parse_cooling(d.pop("cooling", UNSET))

        def _parse_variants(data: object) -> None | PresetSaveVariantsType0 | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                variants_type_0 = PresetSaveVariantsType0.from_dict(data)

                return variants_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | PresetSaveVariantsType0 | Unset, data)

        variants = _parse_variants(d.pop("variants", UNSET))

        preset_save = cls(
            cpu_power_w=cpu_power_w,
            cpu_temp_offset_c=cpu_temp_offset_c,
            gpu_ctgp_offset=gpu_ctgp_offset,
            cpu_freq_mhz=cpu_freq_mhz,
            cpu_tools=cpu_tools,
            gpu_tools=gpu_tools,
            fan_profile=fan_profile,
            dock_profile=dock_profile,
            id=id,
            name=name,
            base=base,
            cooling=cooling,
            variants=variants,
        )

        return preset_save
