from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="Device")


@_attrs_define
class Device:
    """What this runs on, as the firmware says; None where it doesn't.

    Attributes:
        kernel (str):
        model (None | str | Unset):
        ec_firmware (None | str | Unset):
        bios (None | str | Unset):
    """

    kernel: str
    model: None | str | Unset = UNSET
    ec_firmware: None | str | Unset = UNSET
    bios: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        kernel = self.kernel

        model: None | str | Unset
        if isinstance(self.model, Unset):
            model = UNSET
        else:
            model = self.model

        ec_firmware: None | str | Unset
        if isinstance(self.ec_firmware, Unset):
            ec_firmware = UNSET
        else:
            ec_firmware = self.ec_firmware

        bios: None | str | Unset
        if isinstance(self.bios, Unset):
            bios = UNSET
        else:
            bios = self.bios

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "kernel": kernel,
            }
        )
        if model is not UNSET:
            field_dict["model"] = model
        if ec_firmware is not UNSET:
            field_dict["ec_firmware"] = ec_firmware
        if bios is not UNSET:
            field_dict["bios"] = bios

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        kernel = d.pop("kernel")

        def _parse_model(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        model = _parse_model(d.pop("model", UNSET))

        def _parse_ec_firmware(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        ec_firmware = _parse_ec_firmware(d.pop("ec_firmware", UNSET))

        def _parse_bios(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        bios = _parse_bios(d.pop("bios", UNSET))

        device = cls(
            kernel=kernel,
            model=model,
            ec_firmware=ec_firmware,
            bios=bios,
        )

        return device
