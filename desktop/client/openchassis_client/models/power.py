from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from typing_extensions import Self

if TYPE_CHECKING:
    from ..models.cpu_freq_group import CpuFreqGroup
    from ..models.cpu_power import CpuPower
    from ..models.cpu_temp_limit import CpuTempLimit
    from ..models.gpu_power import GpuPower


T = TypeVar("T", bound="Power")


@_attrs_define
class Power:
    """
    Attributes:
        cpu_power (CpuPower):
        cpu_temp_limit (CpuTempLimit):
        gpu_power (GpuPower):
        cpu_freq (CpuFreqGroup):
    """

    cpu_power: CpuPower
    cpu_temp_limit: CpuTempLimit
    gpu_power: GpuPower
    cpu_freq: CpuFreqGroup

    def to_dict(self) -> dict[str, Any]:
        cpu_power = self.cpu_power.to_dict()

        cpu_temp_limit = self.cpu_temp_limit.to_dict()

        gpu_power = self.gpu_power.to_dict()

        cpu_freq = self.cpu_freq.to_dict()

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "cpu_power": cpu_power,
                "cpu_temp_limit": cpu_temp_limit,
                "gpu_power": gpu_power,
                "cpu_freq": cpu_freq,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.cpu_freq_group import CpuFreqGroup
        from ..models.cpu_power import CpuPower
        from ..models.cpu_temp_limit import CpuTempLimit
        from ..models.gpu_power import GpuPower

        d = dict(src_dict)
        cpu_power = CpuPower.from_dict(d.pop("cpu_power"))

        cpu_temp_limit = CpuTempLimit.from_dict(d.pop("cpu_temp_limit"))

        gpu_power = GpuPower.from_dict(d.pop("gpu_power"))

        cpu_freq = CpuFreqGroup.from_dict(d.pop("cpu_freq"))

        power = cls(
            cpu_power=cpu_power,
            cpu_temp_limit=cpu_temp_limit,
            gpu_power=gpu_power,
            cpu_freq=cpu_freq,
        )

        return power
