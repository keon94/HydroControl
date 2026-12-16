# SPDX-License-Identifier: MIT
"""
hydroc.core.ec -- the EC as the engine uses it today.

The transport (acpi_call, the 6 ms gap, the locks, reply parsing) lives in
vendors/chassis/uniwill/ec.py and is re-exported here, so the probe scripts
that import hydroc.core.ec keep working. What stays here until the engine moves to
vendors/ (docs/declarative-vendors.md, steps 4 and 5):

* a write guard that refuses everything: since step 4 the engine writes
  through the machine's class (hydroc.core.machine), whose EC is guarded by
  register name in vendors/chassis/uniwill/ec.py, and never by address;
* the G1's register addresses and helpers (power limits, the custom latch,
  the TCC offset), read-only now, which step 5 removes.

Two windows matter, both reached through the same accessors:

    0x07xx   settings   -- the write side
    0x04xx   ECXP       -- the EC's live values; writes here are accepted and
                           silently discarded
"""

from __future__ import annotations

import time

from vendors.chassis.uniwill.ec import (  # noqa: F401 -- re-exported
    CALL, EC_DELAY_S, ECRR, ECRW, LOCK_PATH, ECUnavailable, ECWriteRejected,
    Transport, parse_reply)
from vendors.compat import override

# --- settings window (writable) ---
REG_AP_OEM         = 0x0741     # bit 0 = ENABLE_MANUAL_CTRL, the master switch
REG_CUSTOM_PROFILE = 0x0727     # bit 6 arms custom TDP/fan control
# TDP settings are a contiguous triple from 0x0783 -- tuxedo-drivers indexes
# them 0/1/2 off that base. PL3 is not addressable here.
REG_TDP_BASE       = 0x0783
REG_PL1_SETTING    = 0x0783     # watts, 0 = firmware default
REG_PL2_SETTING    = 0x0784
REG_PL4_SETTING    = 0x0785     # NOTE: half-scale when double-PL4 is set
# CPU TCC offset: b7 enable, b6:0 degrees below TjMax. The Windows app's
# SetCpuTccOffset(offset, enable) writes 0x80|offset, or 0 when disabled, here
# and nowhere else -- never the CPU's MSR. ADDR_TimAP_TccOffset_Setting in its
# RamFan1p5 map; the generic map reuses 0x0786 for a fan PWM default, but this
# machine runs MyFanManager_RamFan1p5 (tools/diagnostics/hydroc16_g1/TCC-SERVICE-FINDINGS.md).
REG_TCC_OFFSET     = 0x0786
TCC_ENABLE         = 0x80
TCC_OFFSET_MAX     = 63         # the MSR field is 6 bits; the kernel agrees
# The EC's per-mode default offsets, read by GetTccDefaultValue.
REG_TCC_DEFAULTS   = {"balanced": 0x07D8, "office": 0x07D9, "beast": 0x07DA}
REG_FAN_CTRL       = 0x078E     # b3 charging-profile capable, b6 fan control
REG_OEM_4          = 0x07A6     # bits 5:4 charging profile
REG_CHARGE_CTRL    = 0x07B9     # bits 0:6 charge threshold

# --- ECXP live window (read-only in practice) ---
REG_PL1_LIVE       = 0x046A
REG_PL2_LIVE       = 0x046B
REG_PL3_LIVE       = 0x046E
REG_PL4_LIVE       = 0x046F
REG_TURBO          = 0x0466     # bit 0
REG_CYCLE_LO       = 0x04A6     # real cycle count; sysfs cycle_count reads 0
REG_CYCLE_HI       = 0x04A7

BIT_CUSTOM_PROFILE = 1 << 6
BIT_DOUBLE_PL4     = 1 << 7     # 0x0727 b7 -- PL4 is stored at half scale

# uniwill-acpi.c sets this in uniwill_ec_init() and clears it again from a devm
# cleanup action when the module unloads. It is the EC's "host software is in
# control" master switch, and it sits ABOVE the custom-profile latch: with it
# clear, 0x0727 bit 6 still reads armed, power-limit writes are still accepted,
# and the EC quietly ignores all of it and runs its own defaults.
#
# That combination -- everything reporting healthy while nothing takes effect --
# cost an evening and produced a handoff blaming the wrong register.
BIT_ENABLE_MANUAL_CTRL = 1 << 0

TDP_INDEX = {"pl1": 0, "pl2": 1, "pl4": 2}
BIT_HAS_CHARGE_PROFILE = 1 << 3
BIT_HAS_FAN_CTRL = 1 << 6


class EC(Transport):
    """The transport, read-only, with the G1's helpers.

    Nothing writes through this object: what a machine may write is its
    class's business (vendors/), by register name from its data. An address
    reaching here is one no identified machine's data has offered.
    """

    @override
    def may_write(self, addr: int) -> bool:
        return False

    @override
    def refusal(self, addr: int) -> str:
        from hydroc.core import machine
        d = machine.current()
        return (f"0x{addr:04X}: not written -- the engine writes no EC register "
                f"itself; {d.name}'s writes go through its class in vendors/"
                f"{' (' + d.why + ')' if d.why else ''}")

    # -- capability -------------------------------------------------------

    def has_charging_profile(self) -> bool:
        return bool(self.read(REG_FAN_CTRL) & BIT_HAS_CHARGE_PROFILE)

    def has_fan_control(self) -> bool:
        return bool(self.read(REG_FAN_CTRL) & BIT_HAS_FAN_CTRL)

    # -- custom profile latch ---------------------------------------------

    def custom_profile_enabled(self) -> bool:
        return bool(self.read(REG_CUSTOM_PROFILE) & BIT_CUSTOM_PROFILE)

    def set_custom_profile(self, enable: bool) -> None:
        """Arm/disarm custom TDP mode.

        Some Uniwill devices need the bit cleared first for the set to apply;
        tuxedo-drivers does the same. Harmless where it is not needed. The
        laptop's profile LED turns white when this is on.
        """
        with Transport._lock:
          cur = self.read(REG_CUSTOM_PROFILE)
          if enable:
            self.write(REG_CUSTOM_PROFILE, cur & ~BIT_CUSTOM_PROFILE)
            time.sleep(0.05)
            self.write_verify(REG_CUSTOM_PROFILE, cur | BIT_CUSTOM_PROFILE)
          else:
            self.write_verify(REG_CUSTOM_PROFILE, cur & ~BIT_CUSTOM_PROFILE)

    # -- cpu power limits --------------------------------------------------

    def manual_control_enabled(self) -> bool:
        """Is the EC accepting host control at all? (0x0741 bit 0)

        Deliberately only a *reader*. If this is false while uniwill-laptop is
        bound, something has gone wrong that setting the bit behind the
        driver's back would hide rather than fix -- the driver owns this flag,
        and the honest remedy is to reload it.
        """
        return bool(self.read(REG_AP_OEM) & BIT_ENABLE_MANUAL_CTRL)

    def has_double_pl4(self) -> bool:
        """PL4 stored at half scale. tuxedo-drivers reads 0x0727 bit 7."""
        return bool(self.read(REG_CUSTOM_PROFILE) & BIT_DOUBLE_PL4)

    def quantize_power_limit(self, which: str, watts: int) -> int:
        """The value the hardware will actually hold for a requested wattage.

        Half-scale PL4 storage means the register can only express even watts:
        125 W is written as 62 and reads back as 124. Asking for an odd value
        therefore produces a setting the hardware can never report, which is
        indistinguishable from drift and cannot be cleared by re-applying.
        Callers must record the quantized value as intent, not the request.
        """
        if which == "pl4" and watts and self.has_double_pl4():
            return (int(watts) // 2) * 2
        return int(watts)

    def get_power_limits(self) -> dict:
        with Transport._lock:
            dbl = self.has_double_pl4()
            pl4_raw = self.read(REG_PL4_SETTING)
            return {
                "pl1_setting": self.read(REG_PL1_SETTING),
                "pl2_setting": self.read(REG_PL2_SETTING),
                "pl4_setting": pl4_raw * 2 if dbl else pl4_raw,
                "pl4_raw": pl4_raw,
                "double_pl4": dbl,
                "pl1_live": self.read(REG_PL1_LIVE),
                "pl2_live": self.read(REG_PL2_LIVE),
                "pl3_live": self.read(REG_PL3_LIVE),
                # The live mirror stores PL4 at the SAME half scale as the
                # setting register, and this doubled only the setting -- so the
                # UI reported "live 60 W" beside a 120 W setting, and 125 W for
                # a firmware default that is really 250 W. Measured: with the
                # latch armed at a 120 W setting, live reads 60; with it off,
                # live reads 125 against a 250 W ceiling. Both halve.
                "pl4_live": (lambda v: v * 2 if dbl else v)(self.read(REG_PL4_LIVE)),
                "pl4_live_raw": self.read(REG_PL4_LIVE),
            }

    def set_power_limit(self, which: str, watts: int) -> None:
        """Set one of pl1 / pl2 / pl4. 0 means firmware default.

        Requires the custom-profile latch (0x0727 bit 6); without it the write
        is accepted and silently ignored. Hardware.apply() arms it first.

        PL4 is stored at half scale on machines where 0x0727 bit 7 is set, so
        the register holds watts/2 -- reading it raw reports half the truth.
        """
        idx = TDP_INDEX.get(which)
        if idx is None:
            raise ValueError(f"unknown power limit {which!r}")
        ceiling = 250 if which == "pl4" else 125
        if watts != 0 and not 15 <= watts <= ceiling:
            raise ValueError(f"{which} {watts}W out of range (0, or 15-{ceiling})")

        with Transport._lock:
            value = watts
            if idx == 2 and self.has_double_pl4():
                value = watts // 2
            self.write_verify(REG_TDP_BASE + idx, value)

    # -- CPU temperature limit ---------------------------------------------

    def get_tcc_offset(self) -> dict:
        """{"enabled", "offset", "raw"} from 0x0786. Offset is 0 when disabled."""
        raw = self.read(REG_TCC_OFFSET)
        on = bool(raw & TCC_ENABLE)
        return {"enabled": on, "offset": (raw & 0x7F) if on else 0, "raw": raw}

    def set_tcc_offset(self, enabled: bool, offset: int = 0) -> None:
        """Byte for byte what the Windows app writes: 0x80|offset, or 0.

        0 hands the limit back to the firmware. What the EC then applies, and
        whether it re-applies its own value on its own, is what
        tools/diagnostics/hydroc16_g1/tcc_survival_probe.py measures.
        """
        if enabled:
            if not 0 <= offset <= TCC_OFFSET_MAX:
                raise ValueError(f"TCC offset {offset} out of range (0-{TCC_OFFSET_MAX})")
            value = TCC_ENABLE | offset
        else:
            value = 0
        with Transport._lock:
            self.write_verify(REG_TCC_OFFSET, value)

    def get_tcc_defaults(self) -> dict:
        """The EC's stored default offset for each of its own modes."""
        with Transport._lock:
            return {m: self.read(a) for m, a in REG_TCC_DEFAULTS.items()}

    # -- battery -----------------------------------------------------------

    def get_charge_cycles(self) -> int:
        """True cycle count. sysfs cycle_count reports 0 on this machine."""
        return self.read(REG_CYCLE_LO) | (self.read(REG_CYCLE_HI) << 8)
