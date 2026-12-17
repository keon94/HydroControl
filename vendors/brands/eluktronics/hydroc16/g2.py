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
the firmware sets it for Office itself, and the fans ran throughout.

FAN BOOST

Bit 6 of `mode` sends both fans to full (measured 2026-12-16 in Beast: PWM
200 of 200, ~4,700 rpm). The firmware keeps it until it's cleared, and
mode_record doesn't move, so a mode reads the same with it on. A mode write
clears it; the engine sets it again after one.

GPU POWER

The RTX 5090's power, through the EC (measured 2026-12-16; nvidia-smi:
base 95 W, enforced 175 W with gpu_control at 0). The EC takes the offset
only with gpu_latch bit 6 set: without it the same writes changed nothing,
and with it the enforced limit went to 95 + 10 = 105 W. Zeroing them all,
latch last, put 175 W back. Taking it holds the GPU to base + offset,
below the firmware's own 175 W (which includes Dynamic Boost), so the
offset tops out at gpu_ctgp_max (55, i.e. 150 W).

FAN CURVES

The EC's split CPU and GPU tables, measured 2026-12-16: with gpu_latch bit 6
set, both fans followed two tables in turn; without it the GPU fan stopped.
FanTables (vendors/chassis/uniwill/fantables.py) writes them. The latch is
shared with the GPU's power, so neither release clears it while the other
holds it.

Modes with them in force, measured 2026-12-17 (tmp/g2-fancurve-mode.json):
each of the three took within 0.01 s, and the tables, the split, the
custom bit and the latch all stayed; the fans stayed on the table.

CPU POWER

The CPU's limits are the SMU's, sent through ryzen_smu (measured
2026-12-16: both at 100 W held a Beast stress test to 99.8 W from 144.7 W).
They can't be read back, and selecting a mode puts the firmware's back,
which is also how they're released.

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
from vendors.chassis.uniwill.fantables import Curves, FanTableError, FanTables
from vendors.chassis.uniwill.models import FanTableConfig
from vendors.compat import override
from vendors.generic import ryzen_smu, uefi
from vendors.generic.models import Variable, VariableByte
from vendors.models import (CpuPower, FanCurves, FanPoint, GpuMode, GpuModes, GpuPower,
                            Mode, PowerLimit)
from vendors.protocols import MachineError, MachineProtocol, variant

_EC_ERRORS = (ec.ECUnavailable, ec.ECWriteRejected)
_FAN_ERRORS = (*_EC_ERRORS, FanTableError)


@variant("eluktronics/hydroc-16/g2-amd-ryzen_9955hx3d-nvidia-rtx_5090")
class G2(MachineProtocol):
    CAPABILITIES = frozenset({"modes", "gpu_mode", "fan_boost", "gpu_power", "cpu_power",
                              "fan_curve"})

    FOLLOW_S = 2.0                   # the firmware took 0.5 s; allow four times that

    def __init__(self, data, *, transport: ec.Transport | None = None,
                 variables: uefi.Variables | None = None,
                 smu: ryzen_smu.Smu | None = None):
        super().__init__(data)
        self.ec = ec.EC(data.chassis, data.data["registers"], transport)
        self.uefi = variables or uefi.Variables()
        self.smu = smu or ryzen_smu.Smu()
        self.fans = FanTables(self.ec, FanTableConfig.from_data(data.data["fan_curve"]))

    # -- modes ---------------------------------------------------------------

    def _mode_data(self) -> dict:
        return self.data.data["modes"]

    @override
    def modes(self) -> list[Mode]:
        data = self._mode_data()
        order = self.data.data.get("mode_cycle", list(data))
        return [Mode(k, data[k]["label"], data[k].get("description", "").strip(),
                     data[k].get("icon", ""), tuple(data[k].get("refused_on", ())))
                for k in order]

    @override
    def current_mode(self) -> str | None:
        raw = self.ec.read("mode") & ~self.ec.mask("mode", "fan_boost")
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

    # -- fan boost -------------------------------------------------------------

    @override
    def fan_boost(self) -> bool | None:
        return bool(self.ec.read("mode") & self.ec.mask("mode", "fan_boost"))

    @override
    def set_fan_boost(self, on: bool) -> None:
        bit = self.ec.mask("mode", "fan_boost")
        raw = self.ec.read("mode")
        if bool(raw & bit) == on:
            return                     # a write of `mode` is a button press: none needed
        try:
            self.ec.write("mode", raw | bit if on else raw & ~bit)
        except _EC_ERRORS as e:
            raise MachineError(f"fan boost: {e}") from e

    # -- fan curves --------------------------------------------------------------

    @override
    def fan_curves(self) -> FanCurves:
        return self.fans.spec()

    @override
    def current_fan_curves(self) -> dict[str, tuple[FanPoint, ...]] | None:
        return self.fans.current()

    @override
    def set_fan_curves(self, curves: Curves) -> None:
        if not self.ec.field("ap_oem", "manual_control"):
            raise MachineError("the EC isn't under manual control (uniwill-laptop "
                               "sets it as it loads), so it would ignore the "
                               "tables; nothing was written")
        try:
            self.fans.put(curves)
        except _FAN_ERRORS as e:
            raise MachineError(f"fan curves: {e}. Hand the fans back to the "
                               f"system to clear what was written") from e

    @override
    def release_fan_curves(self) -> None:
        try:
            self.fans.release(keep_latch=self._gpu_taken())
        except _FAN_ERRORS as e:
            raise MachineError(f"fan curves: {e}. A power cycle clears it") from e

    # -- GPU power ---------------------------------------------------------------

    def _gpu_power_data(self) -> dict:
        return self.data.data["gpu_power"]

    @override
    def gpu_power(self) -> GpuPower:
        d = self._gpu_power_data()
        top = d["max_w"]
        try:
            fw = self.ec.read("gpu_ctgp_max")
        except _EC_ERRORS:
            fw = 0
        if 0 < fw < top:
            top = fw                   # never past what this firmware says
        return GpuPower(d["min_w"], top, d["base_w"], d.get("note", "").strip())

    def _gpu_taken(self) -> bool:
        return bool(self.ec.read("gpu_latch") & self.ec.mask("gpu_latch", "take_gpu_power")) \
            and self.ec.read("gpu_control") != 0

    @override
    def current_gpu_power(self) -> int | None:
        return self.ec.read("gpu_ctgp") if self._gpu_taken() else None

    @override
    def set_gpu_power(self, offset_w: int) -> None:
        spec = self.gpu_power()
        if not isinstance(offset_w, int) or not spec.min_w <= offset_w <= spec.max_w:
            raise MachineError(f"GPU offset {offset_w!r} W is outside "
                               f"{spec.min_w}..{spec.max_w} W; nothing was written")
        if not self.ec.field("ap_oem", "manual_control"):
            raise MachineError("the EC isn't under manual control (uniwill-laptop "
                               "sets it as it loads), so it would ignore the "
                               "offset; nothing was written")
        latch = self.ec.read("gpu_latch")
        bit = self.ec.mask("gpu_latch", "take_gpu_power")
        # The measured order: the latch, then control, offset, TPP and boost.
        try:
            if not latch & bit:
                self.ec.write("gpu_latch", latch | bit)
            self.ec.write("gpu_control", self._gpu_power_data()["control"])
            self.ec.write("gpu_ctgp", offset_w)
            self.ec.write("gpu_tpp", 0)
            self.ec.write("gpu_dynamic_boost", 0)
        except _EC_ERRORS as e:
            raise MachineError(f"GPU power: {e}. The GPU may be held partly "
                               f"set; hand it back to the system to clear it") from e

    @override
    def release_gpu_power(self) -> None:
        # What the test put back, in its order: offsets, control, latch.
        bit = self.ec.mask("gpu_latch", "take_gpu_power")
        try:
            for name in ("gpu_dynamic_boost", "gpu_tpp", "gpu_ctgp", "gpu_control"):
                if self.ec.read(name):
                    self.ec.write(name, 0)
            latch = self.ec.read("gpu_latch")
            # The fan tables need it too: without it the GPU fan stopped.
            if latch & bit and not self.fans.in_force():
                self.ec.write("gpu_latch", latch & ~bit)
        except _EC_ERRORS as e:
            raise MachineError(f"GPU power: {e}. A power cycle clears it") from e

    # -- CPU power ---------------------------------------------------------------

    def _cpu_power_data(self) -> dict:
        return self.data.data["cpu_power"]

    def _smu_problem(self) -> str | None:
        ok, why = self.smu.available()
        if not ok:
            return why
        want, got = self._cpu_power_data()["smu"]["codename"], self.smu.codename()
        if got != want:
            return (f"ryzen_smu reports CPU family {got}, not the {want} the "
                    f"commands were measured on")
        return None

    @override
    def cpu_power(self) -> CpuPower:
        d = self._cpu_power_data()
        note = d.get("note", "").strip()
        if (why := self._smu_problem()) is not None:
            note = f"Can't be set: {why}. " + note
        return CpuPower(
            limits=tuple(PowerLimit(k, v["label"], v["min_w"], v["max_w"],
                                    v.get("description", "").strip())
                         for k, v in d["limits"].items()),
            readable=False, note=note)

    @override
    def current_cpu_power(self) -> dict[str, int] | None:
        return None                   # the SMU's limits don't read back

    @override
    def set_cpu_power(self, watts: dict[str, int]) -> None:
        limits = self._cpu_power_data()["limits"]
        for lid, w in watts.items():
            if lid not in limits:
                raise MachineError(f"no CPU limit {lid!r}; nothing was sent")
            lo, hi = limits[lid]["min_w"], limits[lid]["max_w"]
            if not isinstance(w, int) or not lo <= w <= hi:
                raise MachineError(f"{limits[lid]['label']} {w!r} W is outside "
                                   f"{lo}..{hi} W; nothing was sent")
        if "short" in watts and "sustained" in watts and watts["short"] < watts["sustained"]:
            raise MachineError(f"Short ({watts['short']} W) is below Sustained "
                               f"({watts['sustained']} W); nothing was sent")
        if (why := self._smu_problem()) is not None:
            raise MachineError(f"CPU power: {why}; nothing was sent")
        sent = []
        for lid in limits:              # the order config/ gives
            if lid not in watts:
                continue
            choices = [(c["mailbox"], c["op"]) for c in limits[lid]["commands"]]
            try:
                self.smu.command(choices, watts[lid] * 1000)
            except (ryzen_smu.SmuError, ValueError) as e:
                done = f" ({', '.join(sent)} already set)" if sent else ""
                raise MachineError(f"{limits[lid]['label']}: {e}{done}") from e
            sent.append(limits[lid]["label"])

    @override
    def release_cpu_power(self) -> None:
        """Select the mode again, through another: the firmware sends its
        own limits with each mode it takes (measured: Balanced, then Beast).
        Fan boost, which a mode write clears, is put back as it was."""
        now = self.current_mode()
        if now is None:
            raise MachineError("the mode reads as none known, so it can't be "
                               "selected again; pick a mode to hand the CPU's "
                               "limits back")
        boost = self.fan_boost()
        order = [m.id for m in self.modes()]
        other = order[(order.index(now) + 1) % len(order)]
        self.apply_mode(other)
        self.apply_mode(now)
        if boost:
            self.set_fan_boost(True)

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
