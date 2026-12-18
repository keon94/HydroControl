# SPDX-License-Identifier: MIT
"""The GPU mode a Uniwill BIOS applies at the next boot: one byte, at the
same offset in one or more UEFI variables, described by a variant's
`gpu_mode:` block (config/schema/chassis/uniwill.yaml).

Every variable holding the byte must agree, and be the size measured; a
variable of any other size isn't the structure measured, and is neither
read nor written. Where the block names an `unlock` variable (the G2's
OemMagicDoor), the firmware keeps the byte only when that is written 0x01
just before, so a missing door refuses the write.

A mode marked `writable: false` is read and shown, never written: the BIOS
menu can't set it, so the BIOS couldn't undo it.
"""

from __future__ import annotations

from collections.abc import Mapping

from vendors.generic import uefi
from vendors.generic.models import Variable, VariableByte
from vendors.models import GpuMode, GpuModes
from vendors.protocols import MachineError


class BiosGpuMode:
    """Reads and writes the GPU mode byte of one variant's firmware."""

    def __init__(self, data: Mapping, variables: uefi.Variables, *, machine: str):
        self.data = data
        self.uefi = variables
        self.machine = machine          # the machine's name, for messages

    def modes(self) -> GpuModes:
        g = self.data
        return GpuModes(
            modes=tuple(GpuMode(k, m["label"], m["note"].strip(),
                                m.get("writable", True), m.get("panel"))
                        for k, m in g["modes"].items()),
            recovery=g["recovery"].strip(),
            igpu_vendor=g.get("igpu_vendor"))

    def current(self) -> str | None:
        byte, _ = self._read()
        return self._by_value().get(byte)

    def set(self, mode: str) -> bool:
        """Store `mode` for the next boot; False if it already is."""
        spec = self._writable(mode)
        door = self._door()
        now, current = self._read()
        if now not in self._by_value():
            raise MachineError(f"the stored value 0x{now:02X} is not a known "
                               f"mode; refusing to overwrite what this build "
                               f"cannot interpret")
        target = spec["value"]
        if now == target:
            return False
        if door:
            self._unlock(door)
        self._write(current, target)
        after, _ = self._read()
        if after != target:
            raise MachineError(f"the firmware variables read 0x{after:02X} after "
                               f"writing 0x{target:02X}. Set the mode in the "
                               f"BIOS to resynchronise")
        return True

    # -- the steps -------------------------------------------------------------

    def _writable(self, mode: str) -> Mapping:
        spec = self.data["modes"].get(mode)
        if spec is None:
            raise MachineError(f"{self.machine} has no GPU mode {mode!r}; nothing was written")
        if not spec.get("writable", True):
            raise MachineError(
                f"{spec['label']} is not offered on the {self.machine}: the BIOS "
                f"menu cannot set it, so the BIOS could not undo it. Nothing "
                f"was written")
        return spec

    def _door(self) -> str | None:
        """The unlock variable's full name, if this firmware has one. Firmware
        that should and lacks it isn't the firmware measured."""
        door = self.data.get("unlock")
        if not door:
            return None
        name = uefi.full_name(door["name"], door["guid"])
        if not self.uefi.exists(name):
            raise MachineError(f"{door['name']} is missing; refusing to write "
                               f"the GPU mode on firmware that lacks it")
        return name

    def _unlock(self, door: str) -> None:
        """The firmware may consume the door as it unlocks, so only the write
        itself is checked. A door that can't be written stops everything:
        the mode is never written blind."""
        try:
            self.uefi.write(door, self.uefi.read(door).attrs, b"\x01")
        except uefi.UefiError as e:
            raise MachineError(f"could not unlock {door.split('-')[0]} ({e}); "
                               f"nothing was written") from e

    def _write(self, current: dict[str, Variable], target: int) -> None:
        offsets = {vb.name: vb.offset for vb in self._variables()}
        for name, var in current.items():
            buf = bytearray(var.data)
            buf[offsets[name]] = target
            try:
                self.uefi.write(name, var.attrs, bytes(buf))
            except uefi.UefiError as e:
                raise MachineError(f"{e}. Set the mode in the BIOS to "
                                   f"resynchronise") from e

    def _variables(self) -> list[VariableByte]:
        """Each variable holding the byte."""
        return [VariableByte(uefi.full_name(v["name"], v["guid"]), v["offset"], v["size"])
                for v in self.data["variables"]]

    def _read(self) -> tuple[int, dict[str, Variable]]:
        """The stored byte, and each variable as read. Raises when a
        variable is missing, isn't the size measured, or they disagree."""
        found, values = {}, set()
        for vb in self._variables():
            try:
                var = self.uefi.read(vb.name)
            except uefi.UefiError as e:
                raise MachineError(str(e)) from e
            if len(var.data) != vb.size:
                raise MachineError(
                    f"{vb.name.split('-')[0]}: expected {vb.size} data bytes, got "
                    f"{len(var.data)} -- refusing to touch a structure this build "
                    f"does not recognise")
            found[vb.name] = var
            values.add(var.data[vb.offset])
        if len(values) != 1:
            raise MachineError("the firmware variables disagree; set the mode "
                               "once in the BIOS to resynchronise")
        return values.pop(), found

    def _by_value(self) -> dict[int, str]:
        return {m["value"]: k for k, m in self.data["modes"].items()}
