from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.native_mode_cpu_power_w_type_0 import NativeModeCpuPowerWType0


T = TypeVar("T", bound="NativeMode")


@_attrs_define
class NativeMode:
    """One of the machine's own modes, the power sources it's refused on,
    and the CPU limits its built-in preset holds (None: the firmware's).

        Attributes:
            id (str):
            name (str):
            label (str):
            icon (str):
            desc (str):
            refused_on (list[str]):
            cpu_power_w (NativeModeCpuPowerWType0 | None | Unset):
    """

    id: str
    name: str
    label: str
    icon: str
    desc: str
    refused_on: list[str]
    cpu_power_w: NativeModeCpuPowerWType0 | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.native_mode_cpu_power_w_type_0 import NativeModeCpuPowerWType0

        id = self.id

        name = self.name

        label = self.label

        icon = self.icon

        desc = self.desc

        refused_on = self.refused_on

        cpu_power_w: dict[str, Any] | None | Unset
        if isinstance(self.cpu_power_w, Unset):
            cpu_power_w = UNSET
        elif isinstance(self.cpu_power_w, NativeModeCpuPowerWType0):
            cpu_power_w = self.cpu_power_w.to_dict()
        else:
            cpu_power_w = self.cpu_power_w

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "id": id,
                "name": name,
                "label": label,
                "icon": icon,
                "desc": desc,
                "refused_on": refused_on,
            }
        )
        if cpu_power_w is not UNSET:
            field_dict["cpu_power_w"] = cpu_power_w

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.native_mode_cpu_power_w_type_0 import NativeModeCpuPowerWType0

        d = dict(src_dict)
        id = d.pop("id")

        name = d.pop("name")

        label = d.pop("label")

        icon = d.pop("icon")

        desc = d.pop("desc")

        refused_on = cast(list[str], d.pop("refused_on"))

        def _parse_cpu_power_w(data: object) -> NativeModeCpuPowerWType0 | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                cpu_power_w_type_0 = NativeModeCpuPowerWType0.from_dict(data)

                return cpu_power_w_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(NativeModeCpuPowerWType0 | None | Unset, data)

        cpu_power_w = _parse_cpu_power_w(d.pop("cpu_power_w", UNSET))

        native_mode = cls(
            id=id,
            name=name,
            label=label,
            icon=icon,
            desc=desc,
            refused_on=refused_on,
            cpu_power_w=cpu_power_w,
        )

        return native_mode
