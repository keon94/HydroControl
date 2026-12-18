from __future__ import annotations

from collections.abc import Mapping
from typing import (
    Any,
    Literal,
    TypeVar,
    cast,
)

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="ModelSummary")


@_attrs_define
class ModelSummary:
    """The machine as the page's banners read it.

    Attributes:
        key (str):
        features (list[str]):
        ec_writes (list[str] | Literal['none']):
        why (str):
        name (None | str | Unset):
    """

    key: str
    features: list[str]
    ec_writes: list[str] | Literal["none"]
    why: str
    name: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        key = self.key

        features = self.features

        ec_writes: list[str] | Literal["none"]
        if isinstance(self.ec_writes, list):
            ec_writes = self.ec_writes

        else:
            ec_writes = self.ec_writes

        why = self.why

        name: None | str | Unset
        if isinstance(self.name, Unset):
            name = UNSET
        else:
            name = self.name

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "key": key,
                "features": features,
                "ec_writes": ec_writes,
                "why": why,
            }
        )
        if name is not UNSET:
            field_dict["name"] = name

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        key = d.pop("key")

        features = cast(list[str], d.pop("features"))

        def _parse_ec_writes(data: object) -> list[str] | Literal["none"]:
            try:
                if not isinstance(data, list):
                    raise TypeError()
                ec_writes_type_0 = cast(list[str], data)

                return ec_writes_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            ec_writes_type_1 = cast(Literal["none"], data)
            if ec_writes_type_1 != "none":
                raise ValueError(
                    f"ec_writes_type_1 must match const 'none', got '{ec_writes_type_1}'"
                )
            return ec_writes_type_1

        ec_writes = _parse_ec_writes(d.pop("ec_writes"))

        why = d.pop("why")

        def _parse_name(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        name = _parse_name(d.pop("name", UNSET))

        model_summary = cls(
            key=key,
            features=features,
            ec_writes=ec_writes,
            why=why,
            name=name,
        )

        return model_summary
