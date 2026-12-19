from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.telemetry_sensors_type_0 import TelemetrySensorsType0


T = TypeVar("T", bound="Telemetry")


@_attrs_define
class Telemetry:
    """The readings: the kernel's, the EC's (its sensors by the machine's
    ids, with their unit's suffix: cpu_temp_c, fan1_rpm), the battery's and,
    when asked, the GPU's; with what a window follows (the count of presets
    put in force, of fan curve changes, the cooling, the gate). A reading
    not taken yet is absent; one that failed, None.

        Attributes:
            package_w (float | None | Unset):
            cpu_load_pct (float | None | Unset):
            cpu_mhz (int | None | Unset):
            sensors (None | TelemetrySensorsType0 | Unset):
            capacity_pct (int | None | Unset):
            charge_now_mah (int | None | Unset):
            charge_full_mah (int | None | Unset):
            charge_full_design_mah (int | None | Unset):
            current_ma (int | None | Unset):
            voltage_mv (int | None | Unset):
            voltage_design_mv (int | None | Unset):
            status (None | str | Unset):
            ac_online (bool | None | Unset):
            volts_per_cell (float | None | Unset):
            coulomb_leg (None | str | Unset):
            coulomb_measured_mah (float | None | Unset):
            coulomb_claimed_mah (int | None | Unset):
            coulomb_ratio (float | None | Unset):
            fabricating (bool | None | Unset):
            gpu_state (None | str | Unset):
            gpu_power_w (float | None | Unset):
            gpu_core_mhz (int | None | Unset):
            gpu_mem_mhz (int | None | Unset):
            gpu_load_pct (int | None | Unset):
            est_charge_mah (float | None | Unset):
            est_rate_ma (float | None | Unset):
            est_samples (int | None | Unset):
            power_source (None | str | Unset):
            preset_seq (int | None | Unset):
            fan_seq (int | None | Unset):
            cooling (None | str | Unset):
            held (bool | None | Unset):
    """

    package_w: float | None | Unset = UNSET
    cpu_load_pct: float | None | Unset = UNSET
    cpu_mhz: int | None | Unset = UNSET
    sensors: None | TelemetrySensorsType0 | Unset = UNSET
    capacity_pct: int | None | Unset = UNSET
    charge_now_mah: int | None | Unset = UNSET
    charge_full_mah: int | None | Unset = UNSET
    charge_full_design_mah: int | None | Unset = UNSET
    current_ma: int | None | Unset = UNSET
    voltage_mv: int | None | Unset = UNSET
    voltage_design_mv: int | None | Unset = UNSET
    status: None | str | Unset = UNSET
    ac_online: bool | None | Unset = UNSET
    volts_per_cell: float | None | Unset = UNSET
    coulomb_leg: None | str | Unset = UNSET
    coulomb_measured_mah: float | None | Unset = UNSET
    coulomb_claimed_mah: int | None | Unset = UNSET
    coulomb_ratio: float | None | Unset = UNSET
    fabricating: bool | None | Unset = UNSET
    gpu_state: None | str | Unset = UNSET
    gpu_power_w: float | None | Unset = UNSET
    gpu_core_mhz: int | None | Unset = UNSET
    gpu_mem_mhz: int | None | Unset = UNSET
    gpu_load_pct: int | None | Unset = UNSET
    est_charge_mah: float | None | Unset = UNSET
    est_rate_ma: float | None | Unset = UNSET
    est_samples: int | None | Unset = UNSET
    power_source: None | str | Unset = UNSET
    preset_seq: int | None | Unset = UNSET
    fan_seq: int | None | Unset = UNSET
    cooling: None | str | Unset = UNSET
    held: bool | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.telemetry_sensors_type_0 import TelemetrySensorsType0

        package_w: float | None | Unset
        if isinstance(self.package_w, Unset):
            package_w = UNSET
        else:
            package_w = self.package_w

        cpu_load_pct: float | None | Unset
        if isinstance(self.cpu_load_pct, Unset):
            cpu_load_pct = UNSET
        else:
            cpu_load_pct = self.cpu_load_pct

        cpu_mhz: int | None | Unset
        if isinstance(self.cpu_mhz, Unset):
            cpu_mhz = UNSET
        else:
            cpu_mhz = self.cpu_mhz

        sensors: dict[str, Any] | None | Unset
        if isinstance(self.sensors, Unset):
            sensors = UNSET
        elif isinstance(self.sensors, TelemetrySensorsType0):
            sensors = self.sensors.to_dict()
        else:
            sensors = self.sensors

        capacity_pct: int | None | Unset
        if isinstance(self.capacity_pct, Unset):
            capacity_pct = UNSET
        else:
            capacity_pct = self.capacity_pct

        charge_now_mah: int | None | Unset
        if isinstance(self.charge_now_mah, Unset):
            charge_now_mah = UNSET
        else:
            charge_now_mah = self.charge_now_mah

        charge_full_mah: int | None | Unset
        if isinstance(self.charge_full_mah, Unset):
            charge_full_mah = UNSET
        else:
            charge_full_mah = self.charge_full_mah

        charge_full_design_mah: int | None | Unset
        if isinstance(self.charge_full_design_mah, Unset):
            charge_full_design_mah = UNSET
        else:
            charge_full_design_mah = self.charge_full_design_mah

        current_ma: int | None | Unset
        if isinstance(self.current_ma, Unset):
            current_ma = UNSET
        else:
            current_ma = self.current_ma

        voltage_mv: int | None | Unset
        if isinstance(self.voltage_mv, Unset):
            voltage_mv = UNSET
        else:
            voltage_mv = self.voltage_mv

        voltage_design_mv: int | None | Unset
        if isinstance(self.voltage_design_mv, Unset):
            voltage_design_mv = UNSET
        else:
            voltage_design_mv = self.voltage_design_mv

        status: None | str | Unset
        if isinstance(self.status, Unset):
            status = UNSET
        else:
            status = self.status

        ac_online: bool | None | Unset
        if isinstance(self.ac_online, Unset):
            ac_online = UNSET
        else:
            ac_online = self.ac_online

        volts_per_cell: float | None | Unset
        if isinstance(self.volts_per_cell, Unset):
            volts_per_cell = UNSET
        else:
            volts_per_cell = self.volts_per_cell

        coulomb_leg: None | str | Unset
        if isinstance(self.coulomb_leg, Unset):
            coulomb_leg = UNSET
        else:
            coulomb_leg = self.coulomb_leg

        coulomb_measured_mah: float | None | Unset
        if isinstance(self.coulomb_measured_mah, Unset):
            coulomb_measured_mah = UNSET
        else:
            coulomb_measured_mah = self.coulomb_measured_mah

        coulomb_claimed_mah: int | None | Unset
        if isinstance(self.coulomb_claimed_mah, Unset):
            coulomb_claimed_mah = UNSET
        else:
            coulomb_claimed_mah = self.coulomb_claimed_mah

        coulomb_ratio: float | None | Unset
        if isinstance(self.coulomb_ratio, Unset):
            coulomb_ratio = UNSET
        else:
            coulomb_ratio = self.coulomb_ratio

        fabricating: bool | None | Unset
        if isinstance(self.fabricating, Unset):
            fabricating = UNSET
        else:
            fabricating = self.fabricating

        gpu_state: None | str | Unset
        if isinstance(self.gpu_state, Unset):
            gpu_state = UNSET
        else:
            gpu_state = self.gpu_state

        gpu_power_w: float | None | Unset
        if isinstance(self.gpu_power_w, Unset):
            gpu_power_w = UNSET
        else:
            gpu_power_w = self.gpu_power_w

        gpu_core_mhz: int | None | Unset
        if isinstance(self.gpu_core_mhz, Unset):
            gpu_core_mhz = UNSET
        else:
            gpu_core_mhz = self.gpu_core_mhz

        gpu_mem_mhz: int | None | Unset
        if isinstance(self.gpu_mem_mhz, Unset):
            gpu_mem_mhz = UNSET
        else:
            gpu_mem_mhz = self.gpu_mem_mhz

        gpu_load_pct: int | None | Unset
        if isinstance(self.gpu_load_pct, Unset):
            gpu_load_pct = UNSET
        else:
            gpu_load_pct = self.gpu_load_pct

        est_charge_mah: float | None | Unset
        if isinstance(self.est_charge_mah, Unset):
            est_charge_mah = UNSET
        else:
            est_charge_mah = self.est_charge_mah

        est_rate_ma: float | None | Unset
        if isinstance(self.est_rate_ma, Unset):
            est_rate_ma = UNSET
        else:
            est_rate_ma = self.est_rate_ma

        est_samples: int | None | Unset
        if isinstance(self.est_samples, Unset):
            est_samples = UNSET
        else:
            est_samples = self.est_samples

        power_source: None | str | Unset
        if isinstance(self.power_source, Unset):
            power_source = UNSET
        else:
            power_source = self.power_source

        preset_seq: int | None | Unset
        if isinstance(self.preset_seq, Unset):
            preset_seq = UNSET
        else:
            preset_seq = self.preset_seq

        fan_seq: int | None | Unset
        if isinstance(self.fan_seq, Unset):
            fan_seq = UNSET
        else:
            fan_seq = self.fan_seq

        cooling: None | str | Unset
        if isinstance(self.cooling, Unset):
            cooling = UNSET
        else:
            cooling = self.cooling

        held: bool | None | Unset
        if isinstance(self.held, Unset):
            held = UNSET
        else:
            held = self.held

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if package_w is not UNSET:
            field_dict["package_w"] = package_w
        if cpu_load_pct is not UNSET:
            field_dict["cpu_load_pct"] = cpu_load_pct
        if cpu_mhz is not UNSET:
            field_dict["cpu_mhz"] = cpu_mhz
        if sensors is not UNSET:
            field_dict["sensors"] = sensors
        if capacity_pct is not UNSET:
            field_dict["capacity_pct"] = capacity_pct
        if charge_now_mah is not UNSET:
            field_dict["charge_now_mah"] = charge_now_mah
        if charge_full_mah is not UNSET:
            field_dict["charge_full_mah"] = charge_full_mah
        if charge_full_design_mah is not UNSET:
            field_dict["charge_full_design_mah"] = charge_full_design_mah
        if current_ma is not UNSET:
            field_dict["current_ma"] = current_ma
        if voltage_mv is not UNSET:
            field_dict["voltage_mv"] = voltage_mv
        if voltage_design_mv is not UNSET:
            field_dict["voltage_design_mv"] = voltage_design_mv
        if status is not UNSET:
            field_dict["status"] = status
        if ac_online is not UNSET:
            field_dict["ac_online"] = ac_online
        if volts_per_cell is not UNSET:
            field_dict["volts_per_cell"] = volts_per_cell
        if coulomb_leg is not UNSET:
            field_dict["coulomb_leg"] = coulomb_leg
        if coulomb_measured_mah is not UNSET:
            field_dict["coulomb_measured_mah"] = coulomb_measured_mah
        if coulomb_claimed_mah is not UNSET:
            field_dict["coulomb_claimed_mah"] = coulomb_claimed_mah
        if coulomb_ratio is not UNSET:
            field_dict["coulomb_ratio"] = coulomb_ratio
        if fabricating is not UNSET:
            field_dict["fabricating"] = fabricating
        if gpu_state is not UNSET:
            field_dict["gpu_state"] = gpu_state
        if gpu_power_w is not UNSET:
            field_dict["gpu_power_w"] = gpu_power_w
        if gpu_core_mhz is not UNSET:
            field_dict["gpu_core_mhz"] = gpu_core_mhz
        if gpu_mem_mhz is not UNSET:
            field_dict["gpu_mem_mhz"] = gpu_mem_mhz
        if gpu_load_pct is not UNSET:
            field_dict["gpu_load_pct"] = gpu_load_pct
        if est_charge_mah is not UNSET:
            field_dict["est_charge_mah"] = est_charge_mah
        if est_rate_ma is not UNSET:
            field_dict["est_rate_ma"] = est_rate_ma
        if est_samples is not UNSET:
            field_dict["est_samples"] = est_samples
        if power_source is not UNSET:
            field_dict["power_source"] = power_source
        if preset_seq is not UNSET:
            field_dict["preset_seq"] = preset_seq
        if fan_seq is not UNSET:
            field_dict["fan_seq"] = fan_seq
        if cooling is not UNSET:
            field_dict["cooling"] = cooling
        if held is not UNSET:
            field_dict["held"] = held

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.telemetry_sensors_type_0 import TelemetrySensorsType0

        d = dict(src_dict)

        def _parse_package_w(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        package_w = _parse_package_w(d.pop("package_w", UNSET))

        def _parse_cpu_load_pct(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        cpu_load_pct = _parse_cpu_load_pct(d.pop("cpu_load_pct", UNSET))

        def _parse_cpu_mhz(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        cpu_mhz = _parse_cpu_mhz(d.pop("cpu_mhz", UNSET))

        def _parse_sensors(data: object) -> None | TelemetrySensorsType0 | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                sensors_type_0 = TelemetrySensorsType0.from_dict(data)

                return sensors_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | TelemetrySensorsType0 | Unset, data)

        sensors = _parse_sensors(d.pop("sensors", UNSET))

        def _parse_capacity_pct(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        capacity_pct = _parse_capacity_pct(d.pop("capacity_pct", UNSET))

        def _parse_charge_now_mah(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        charge_now_mah = _parse_charge_now_mah(d.pop("charge_now_mah", UNSET))

        def _parse_charge_full_mah(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        charge_full_mah = _parse_charge_full_mah(d.pop("charge_full_mah", UNSET))

        def _parse_charge_full_design_mah(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        charge_full_design_mah = _parse_charge_full_design_mah(
            d.pop("charge_full_design_mah", UNSET)
        )

        def _parse_current_ma(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        current_ma = _parse_current_ma(d.pop("current_ma", UNSET))

        def _parse_voltage_mv(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        voltage_mv = _parse_voltage_mv(d.pop("voltage_mv", UNSET))

        def _parse_voltage_design_mv(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        voltage_design_mv = _parse_voltage_design_mv(d.pop("voltage_design_mv", UNSET))

        def _parse_status(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        status = _parse_status(d.pop("status", UNSET))

        def _parse_ac_online(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        ac_online = _parse_ac_online(d.pop("ac_online", UNSET))

        def _parse_volts_per_cell(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        volts_per_cell = _parse_volts_per_cell(d.pop("volts_per_cell", UNSET))

        def _parse_coulomb_leg(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        coulomb_leg = _parse_coulomb_leg(d.pop("coulomb_leg", UNSET))

        def _parse_coulomb_measured_mah(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        coulomb_measured_mah = _parse_coulomb_measured_mah(
            d.pop("coulomb_measured_mah", UNSET)
        )

        def _parse_coulomb_claimed_mah(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        coulomb_claimed_mah = _parse_coulomb_claimed_mah(
            d.pop("coulomb_claimed_mah", UNSET)
        )

        def _parse_coulomb_ratio(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        coulomb_ratio = _parse_coulomb_ratio(d.pop("coulomb_ratio", UNSET))

        def _parse_fabricating(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        fabricating = _parse_fabricating(d.pop("fabricating", UNSET))

        def _parse_gpu_state(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        gpu_state = _parse_gpu_state(d.pop("gpu_state", UNSET))

        def _parse_gpu_power_w(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        gpu_power_w = _parse_gpu_power_w(d.pop("gpu_power_w", UNSET))

        def _parse_gpu_core_mhz(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        gpu_core_mhz = _parse_gpu_core_mhz(d.pop("gpu_core_mhz", UNSET))

        def _parse_gpu_mem_mhz(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        gpu_mem_mhz = _parse_gpu_mem_mhz(d.pop("gpu_mem_mhz", UNSET))

        def _parse_gpu_load_pct(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        gpu_load_pct = _parse_gpu_load_pct(d.pop("gpu_load_pct", UNSET))

        def _parse_est_charge_mah(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        est_charge_mah = _parse_est_charge_mah(d.pop("est_charge_mah", UNSET))

        def _parse_est_rate_ma(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        est_rate_ma = _parse_est_rate_ma(d.pop("est_rate_ma", UNSET))

        def _parse_est_samples(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        est_samples = _parse_est_samples(d.pop("est_samples", UNSET))

        def _parse_power_source(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        power_source = _parse_power_source(d.pop("power_source", UNSET))

        def _parse_preset_seq(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        preset_seq = _parse_preset_seq(d.pop("preset_seq", UNSET))

        def _parse_fan_seq(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        fan_seq = _parse_fan_seq(d.pop("fan_seq", UNSET))

        def _parse_cooling(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        cooling = _parse_cooling(d.pop("cooling", UNSET))

        def _parse_held(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        held = _parse_held(d.pop("held", UNSET))

        telemetry = cls(
            package_w=package_w,
            cpu_load_pct=cpu_load_pct,
            cpu_mhz=cpu_mhz,
            sensors=sensors,
            capacity_pct=capacity_pct,
            charge_now_mah=charge_now_mah,
            charge_full_mah=charge_full_mah,
            charge_full_design_mah=charge_full_design_mah,
            current_ma=current_ma,
            voltage_mv=voltage_mv,
            voltage_design_mv=voltage_design_mv,
            status=status,
            ac_online=ac_online,
            volts_per_cell=volts_per_cell,
            coulomb_leg=coulomb_leg,
            coulomb_measured_mah=coulomb_measured_mah,
            coulomb_claimed_mah=coulomb_claimed_mah,
            coulomb_ratio=coulomb_ratio,
            fabricating=fabricating,
            gpu_state=gpu_state,
            gpu_power_w=gpu_power_w,
            gpu_core_mhz=gpu_core_mhz,
            gpu_mem_mhz=gpu_mem_mhz,
            gpu_load_pct=gpu_load_pct,
            est_charge_mah=est_charge_mah,
            est_rate_ma=est_rate_ma,
            est_samples=est_samples,
            power_source=power_source,
            preset_seq=preset_seq,
            fan_seq=fan_seq,
            cooling=cooling,
            held=held,
        )

        return telemetry
