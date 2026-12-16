# SPDX-License-Identifier: MIT
"""The HYDROC-16 G2: AMD, EC project ID 0x1A. Measured on one, 2026-12-15,
EC 1.50 and BIOS N.1.39ELU10.

MODES

The firmware runs the modes itself. With uniwill-laptop loaded, ONE write of
the mode's value to `mode` (0x0751) does exactly what a press of the
profile button does, LED included, and the firmware records the mode it
took in `mode_record` (0x07E8) within half a second. Nothing else is
written: not the latch, not power limits, not fan tables (the G2's tables
have not been read). The CPU limits live in the SMU and the firmware moves
them.

A write is confirmed against `mode_record`, not just read back: a byte the
EC stores but doesn't act on reads back fine. The measurements were taken
with 0x0727 at 0x00, and some boots leave it at 0x40; if the firmware
doesn't follow there, apply_mode() says so instead of reporting a mode that
isn't in force.

Bit 7 of the value is the Office bit here, not the G1's fan-stopping bit:
the firmware sets it for Office itself, and the fans ran throughout. Fan
boost (bit 6) has not been measured, so it isn't offered.

GPU MODE

One byte at offset 0x62 of OemMagicVariable, which the firmware keeps only
when OemMagicDoor is written 0x01 just before (both from the vendor's
Windows tool, proven on this machine). That tool also writes the EC's copy
at 0x072A; this doesn't need to: an NVRAM-only write, dGPU -> Hybrid with
0x072A left at dGPU, booted into Hybrid, and the BIOS had rewritten 0x072A
to match (measured 2026-12-15).

A mode marked `writable: false` (iGPU only) is read and shown, never
written: the G2's BIOS menu can't set it, so the BIOS couldn't undo it.
"""

from __future__ import annotations

from vendors.chassis.uniwill import ec
from vendors.compat import override
from vendors.generic import uefi
from vendors.generic.models import Variable, VariableByte
from vendors.models import GpuMode, GpuModes, Mode
from vendors.protocols import MachineError, MachineProtocol, variant


@variant("eluktronics/hydroc-16/g2")
class G2(MachineProtocol):
    CAPABILITIES = frozenset({"modes", "gpu_mode"})

    FOLLOW_S = 2.0                   # the firmware took 0.5 s; allow four times that

    def __init__(self, data, *, transport: ec.Transport | None = None,
                 variables: uefi.Variables | None = None):
        super().__init__(data)
        self.ec = ec.EC(data.chassis, data.data["registers"], transport)
        self.uefi = variables or uefi.Variables()

    # -- modes ---------------------------------------------------------------

    def _mode_data(self) -> dict:
        return self.data.data["modes"]

    @override
    def modes(self) -> list[Mode]:
        data = self._mode_data()
        order = self.data.data.get("mode_cycle", list(data))
        return [Mode(k, data[k]["label"], data[k].get("description", "").strip())
                for k in order]

    @override
    def current_mode(self) -> str | None:
        raw = self.ec.read("mode")
        for name, m in self._mode_data().items():
            if raw == m["value"] or raw in m.get("reads", []):
                return name
        return None

    @override
    def apply_mode(self, mode: str) -> None:
        spec = self._mode_data().get(mode)
        if spec is None:
            raise MachineError(f"{self.name} has no mode {mode!r}; nothing was written")
        value = spec["value"]
        self.ec.write("mode", value)
        mask = self.ec.mask("mode_record", "beast", "office")
        got = self.ec.wait_for("mode_record", mask, value & mask, self.FOLLOW_S)
        if got is not None:
            reg = self.ec.registers["mode_record"]["addr"]
            raise MachineError(
                f"wrote 0x{value:02X} ({spec['label']}) but the firmware did "
                f"not take it: 0x{reg:04X} still reads 0x{got:02X} after "
                f"{self.FOLLOW_S:.0f} s")

    # -- GPU mode --------------------------------------------------------------

    def _gpu(self) -> dict:
        return self.data.data["gpu_mode"]

    @override
    def gpu_modes(self) -> GpuModes:
        g = self._gpu()
        return GpuModes(
            modes=tuple(GpuMode(k, m["label"], m["note"].strip(),
                                m.get("writable", True), m.get("panel"))
                        for k, m in g["modes"].items()),
            recovery=g["recovery"].strip(),
            igpu_vendor=g.get("igpu_vendor"))

    def _variables(self) -> list[VariableByte]:
        """Each variable holding the byte."""
        return [VariableByte(uefi.full_name(v["name"], v["guid"]), v["offset"], v["size"])
                for v in self._gpu()["variables"]]

    def _read_gpu(self) -> tuple[int, dict[str, Variable]]:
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
        return {m["value"]: k for k, m in self._gpu()["modes"].items()}

    @override
    def current_gpu_mode(self) -> str | None:
        byte, _ = self._read_gpu()
        return self._by_value().get(byte)

    @override
    def set_gpu_mode(self, mode: str) -> bool:
        g = self._gpu()
        spec = g["modes"].get(mode)
        if spec is None:
            raise MachineError(f"{self.name} has no GPU mode {mode!r}; nothing was written")
        if not spec.get("writable", True):
            raise MachineError(
                f"{spec['label']} is not offered on the {self.name}: the BIOS "
                f"menu cannot set it, so the BIOS could not undo it. Nothing "
                f"was written")
        door = g.get("unlock")
        door_name = uefi.full_name(door["name"], door["guid"]) if door else None
        if door_name and not self.uefi.exists(door_name):
            # Never created: firmware without the door is not the firmware
            # this was measured on.
            raise MachineError(f"{door['name']} is missing; refusing to write "
                               f"the GPU mode on firmware that lacks it")

        now, current = self._read_gpu()
        if now not in self._by_value():
            raise MachineError(f"the stored value 0x{now:02X} is not a known "
                               f"mode; refusing to overwrite what this build "
                               f"cannot interpret")
        target = spec["value"]
        if now == target:
            return False

        if door_name:
            # The firmware may consume the door as it unlocks, so only the
            # write itself is checked. A door that can't be written stops
            # everything: the mode is never written blind.
            try:
                self.uefi.write(door_name, self.uefi.read(door_name).attrs, b"\x01")
            except uefi.UefiError as e:
                raise MachineError(f"could not unlock {door['name']} ({e}); "
                                   f"nothing was written") from e
        offsets = {vb.name: vb.offset for vb in self._variables()}
        for name, var in current.items():
            buf = bytearray(var.data)
            buf[offsets[name]] = target
            try:
                self.uefi.write(name, var.attrs, bytes(buf))
            except uefi.UefiError as e:
                raise MachineError(f"{e}. Set the mode in the BIOS to "
                                   f"resynchronise") from e

        after, _ = self._read_gpu()
        if after != target:
            raise MachineError(f"the firmware variables read 0x{after:02X} after "
                               f"writing 0x{target:02X}. Set the mode in the "
                               f"BIOS to resynchronise")
        return True
