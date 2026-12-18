from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.gpu_mode_info import GpuModeInfo


T = TypeVar("T", bound="Gpu")


@_attrs_define
class Gpu:
    """The GPU's mode, as stored for boot; the GPUs present, and how to
    get back if a mode leaves no desktop. Absent where the machine has none.

        Attributes:
            supported (bool):
            error (None | str | Unset):
            writable (bool | None | Unset):
            igpu_present (bool | None | Unset):
            dgpu_present (bool | None | Unset):
            recovery (None | str | Unset):
            modes (list[GpuModeInfo] | None | Unset):
            mode (None | str | Unset):
            label (None | str | Unset):
            note (None | str | Unset):
            panel_gpu (None | str | Unset):
            reboot_pending (bool | None | Unset):
    """

    supported: bool
    error: None | str | Unset = UNSET
    writable: bool | None | Unset = UNSET
    igpu_present: bool | None | Unset = UNSET
    dgpu_present: bool | None | Unset = UNSET
    recovery: None | str | Unset = UNSET
    modes: list[GpuModeInfo] | None | Unset = UNSET
    mode: None | str | Unset = UNSET
    label: None | str | Unset = UNSET
    note: None | str | Unset = UNSET
    panel_gpu: None | str | Unset = UNSET
    reboot_pending: bool | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        supported = self.supported

        error: None | str | Unset
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        writable: bool | None | Unset
        if isinstance(self.writable, Unset):
            writable = UNSET
        else:
            writable = self.writable

        igpu_present: bool | None | Unset
        if isinstance(self.igpu_present, Unset):
            igpu_present = UNSET
        else:
            igpu_present = self.igpu_present

        dgpu_present: bool | None | Unset
        if isinstance(self.dgpu_present, Unset):
            dgpu_present = UNSET
        else:
            dgpu_present = self.dgpu_present

        recovery: None | str | Unset
        if isinstance(self.recovery, Unset):
            recovery = UNSET
        else:
            recovery = self.recovery

        modes: list[dict[str, Any]] | None | Unset
        if isinstance(self.modes, Unset):
            modes = UNSET
        elif isinstance(self.modes, list):
            modes = []
            for modes_type_0_item_data in self.modes:
                modes_type_0_item = modes_type_0_item_data.to_dict()
                modes.append(modes_type_0_item)

        else:
            modes = self.modes

        mode: None | str | Unset
        if isinstance(self.mode, Unset):
            mode = UNSET
        else:
            mode = self.mode

        label: None | str | Unset
        if isinstance(self.label, Unset):
            label = UNSET
        else:
            label = self.label

        note: None | str | Unset
        if isinstance(self.note, Unset):
            note = UNSET
        else:
            note = self.note

        panel_gpu: None | str | Unset
        if isinstance(self.panel_gpu, Unset):
            panel_gpu = UNSET
        else:
            panel_gpu = self.panel_gpu

        reboot_pending: bool | None | Unset
        if isinstance(self.reboot_pending, Unset):
            reboot_pending = UNSET
        else:
            reboot_pending = self.reboot_pending

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "supported": supported,
            }
        )
        if error is not UNSET:
            field_dict["error"] = error
        if writable is not UNSET:
            field_dict["writable"] = writable
        if igpu_present is not UNSET:
            field_dict["igpu_present"] = igpu_present
        if dgpu_present is not UNSET:
            field_dict["dgpu_present"] = dgpu_present
        if recovery is not UNSET:
            field_dict["recovery"] = recovery
        if modes is not UNSET:
            field_dict["modes"] = modes
        if mode is not UNSET:
            field_dict["mode"] = mode
        if label is not UNSET:
            field_dict["label"] = label
        if note is not UNSET:
            field_dict["note"] = note
        if panel_gpu is not UNSET:
            field_dict["panel_gpu"] = panel_gpu
        if reboot_pending is not UNSET:
            field_dict["reboot_pending"] = reboot_pending

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.gpu_mode_info import GpuModeInfo

        d = dict(src_dict)
        supported = d.pop("supported")

        def _parse_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error = _parse_error(d.pop("error", UNSET))

        def _parse_writable(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        writable = _parse_writable(d.pop("writable", UNSET))

        def _parse_igpu_present(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        igpu_present = _parse_igpu_present(d.pop("igpu_present", UNSET))

        def _parse_dgpu_present(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        dgpu_present = _parse_dgpu_present(d.pop("dgpu_present", UNSET))

        def _parse_recovery(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        recovery = _parse_recovery(d.pop("recovery", UNSET))

        def _parse_modes(data: object) -> list[GpuModeInfo] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                modes_type_0 = []
                _modes_type_0 = data
                for modes_type_0_item_data in _modes_type_0:
                    modes_type_0_item = GpuModeInfo.from_dict(modes_type_0_item_data)

                    modes_type_0.append(modes_type_0_item)

                return modes_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[GpuModeInfo] | None | Unset, data)

        modes = _parse_modes(d.pop("modes", UNSET))

        def _parse_mode(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        mode = _parse_mode(d.pop("mode", UNSET))

        def _parse_label(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        label = _parse_label(d.pop("label", UNSET))

        def _parse_note(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        note = _parse_note(d.pop("note", UNSET))

        def _parse_panel_gpu(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        panel_gpu = _parse_panel_gpu(d.pop("panel_gpu", UNSET))

        def _parse_reboot_pending(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        reboot_pending = _parse_reboot_pending(d.pop("reboot_pending", UNSET))

        gpu = cls(
            supported=supported,
            error=error,
            writable=writable,
            igpu_present=igpu_present,
            dgpu_present=dgpu_present,
            recovery=recovery,
            modes=modes,
            mode=mode,
            label=label,
            note=note,
            panel_gpu=panel_gpu,
            reboot_pending=reboot_pending,
        )

        return gpu
