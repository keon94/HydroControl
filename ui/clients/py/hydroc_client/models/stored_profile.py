from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from typing_extensions import Self

from ..types import UNSET, Unset

T = TypeVar("T", bound="StoredProfile")


@_attrs_define
class StoredProfile:
    """The factory profile stored for the panel: where, from where, when
    (seconds since the epoch), and its header.

        Attributes:
            path (str):
            panel_id (None | str | Unset):
            source (None | str | Unset):
            stored (int | None | Unset):
            size (int | None | Unset):
            version (None | str | Unset):
            class_ (None | str | Unset):
            colour_space (None | str | Unset):
            pcs (None | str | Unset):
            description (None | str | Unset):
    """

    path: str
    panel_id: None | str | Unset = UNSET
    source: None | str | Unset = UNSET
    stored: int | None | Unset = UNSET
    size: int | None | Unset = UNSET
    version: None | str | Unset = UNSET
    class_: None | str | Unset = UNSET
    colour_space: None | str | Unset = UNSET
    pcs: None | str | Unset = UNSET
    description: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        path = self.path

        panel_id: None | str | Unset
        if isinstance(self.panel_id, Unset):
            panel_id = UNSET
        else:
            panel_id = self.panel_id

        source: None | str | Unset
        if isinstance(self.source, Unset):
            source = UNSET
        else:
            source = self.source

        stored: int | None | Unset
        if isinstance(self.stored, Unset):
            stored = UNSET
        else:
            stored = self.stored

        size: int | None | Unset
        if isinstance(self.size, Unset):
            size = UNSET
        else:
            size = self.size

        version: None | str | Unset
        if isinstance(self.version, Unset):
            version = UNSET
        else:
            version = self.version

        class_: None | str | Unset
        if isinstance(self.class_, Unset):
            class_ = UNSET
        else:
            class_ = self.class_

        colour_space: None | str | Unset
        if isinstance(self.colour_space, Unset):
            colour_space = UNSET
        else:
            colour_space = self.colour_space

        pcs: None | str | Unset
        if isinstance(self.pcs, Unset):
            pcs = UNSET
        else:
            pcs = self.pcs

        description: None | str | Unset
        if isinstance(self.description, Unset):
            description = UNSET
        else:
            description = self.description

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "path": path,
            }
        )
        if panel_id is not UNSET:
            field_dict["panel_id"] = panel_id
        if source is not UNSET:
            field_dict["source"] = source
        if stored is not UNSET:
            field_dict["stored"] = stored
        if size is not UNSET:
            field_dict["size"] = size
        if version is not UNSET:
            field_dict["version"] = version
        if class_ is not UNSET:
            field_dict["class"] = class_
        if colour_space is not UNSET:
            field_dict["colour_space"] = colour_space
        if pcs is not UNSET:
            field_dict["pcs"] = pcs
        if description is not UNSET:
            field_dict["description"] = description

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        path = d.pop("path")

        def _parse_panel_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        panel_id = _parse_panel_id(d.pop("panel_id", UNSET))

        def _parse_source(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        source = _parse_source(d.pop("source", UNSET))

        def _parse_stored(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        stored = _parse_stored(d.pop("stored", UNSET))

        def _parse_size(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        size = _parse_size(d.pop("size", UNSET))

        def _parse_version(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        version = _parse_version(d.pop("version", UNSET))

        def _parse_class_(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        class_ = _parse_class_(d.pop("class", UNSET))

        def _parse_colour_space(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        colour_space = _parse_colour_space(d.pop("colour_space", UNSET))

        def _parse_pcs(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        pcs = _parse_pcs(d.pop("pcs", UNSET))

        def _parse_description(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        description = _parse_description(d.pop("description", UNSET))

        stored_profile = cls(
            path=path,
            panel_id=panel_id,
            source=source,
            stored=stored,
            size=size,
            version=version,
            class_=class_,
            colour_space=colour_space,
            pcs=pcs,
            description=description,
        )

        return stored_profile
