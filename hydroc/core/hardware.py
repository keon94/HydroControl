# SPDX-License-Identifier: MIT
"""
hydroc.core.hardware — the persistent settings surface.

Two rules drive the design:

1. Ask the machine, never the hardware. Each setting is a capability of the
   machine's class (hydroc.core.machine), which reaches the hardware through
   its data in config/ or its chassis's kernel driver. This module knows no
   sysfs path, register or driver name. While the machine is unidentified,
   readings still come from the chassis's driver (found by DMI); nothing is
   written.

2. Read hardware, never trust stored preferences. Much of what a laptop's
   firmware holds is volatile and reverts on every power cycle. A UI that
   renders a saved preference as live state will confidently lie after every
   reboot.

apply() therefore computes a diff between desired and actual, applies only what
differs, and has each capability confirm its own write.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from dataclasses import asdict

from hydroc.core import machine
from hydroc.core.models import Change, Group
from hydroc.gpu import mode as gpumode
from hydroc.fans import curves as fans
from hydroc.performance import tools
from hydroc.performance.cpuload import CpuLoad
from hydroc.fans.state import FanState
from vendors.protocols import MachineError, MachineProtocol, Unsupported

# What a native mode takes over where a machine's custom profile is the
# opposite of its modes (the G1's latch; no class has it now), listed once
# because apply() and drift() have to agree about it.
#
# apply() strips these from the desired settings -- leaving them in would put
# the machine back into custom control on the next reconcile. drift() did not
# strip them once, so a profile holding both native_mode and cpu_pl1: 75
# reported drift on every poll, forever, against a value no write would ever
# change. That is the banner that would not go away.
#
# The GROUPS below are not among them: they sit on top of whichever mode is
# in force, each with its own switch back to the system's.
NATIVE_OWNED = ("custom_profile", "cpu_pl1", "cpu_pl2", "cpu_pl4")

# What the user can take over from the firmware, a group at a time, in the
# order apply() writes them: after the mode (which may reset them), CPU
# before GPU before fans; the CPU's frequency range, which no mode touches,
# last. By name: GROUP.
GROUPS = (
    Group("cpu_power", "cpu_power_system", ("cpu_power_w",), "release_cpu_power"),
    Group("gpu_power", "gpu_power_system", ("gpu_ctgp_offset",), "release_gpu_power"),
    Group("fan_curve", "fan_curve_system", ("fan_curve_cpu", "fan_curve_gpu"),
          "release_fan_curves"),
    Group("cpu_freq", "cpu_freq_system", ("cpu_freq_mhz",), "release_cpu_freq"),
)
GROUP = {g.capability: g for g in GROUPS}

# Settings that belong to a capability of the machine (hydroc/core/machine.py).
# On a machine without it they are neither written nor reported as drift:
# they are not unset intent, they are controls this machine does not have.
# A capability no class offers yet (until it is measured on a machine) is
# unsupported everywhere, so its keys always go.
FEATURE_KEYS = {
    "modes": ("native_mode",),
    "fan_boost": ("fan_boost",),
    # The G1's, which no class has: kept so a saved profile's are dropped.
    "custom_profile": ("custom_profile",),
    "power_limits": ("cpu_pl1", "cpu_pl2", "cpu_pl4"),
    "tcc_offset": ("cpu_tcc_enable", "cpu_tcc_offset"),
    **{g.capability: (g.switch, *g.keys) for g in GROUPS},
}


def is_system(group: Group, settings: dict) -> bool:
    """The group is the system's in `settings`: its switch is on, or unset."""
    return settings.get(group.switch) is not False


def same(want, have) -> bool:
    """A desired value holds. A dict holds when each limit it names does:
    the ones it leaves out are left as they are."""
    if isinstance(want, dict) and isinstance(have, dict):
        return all(have.get(k) == v for k, v in want.items())
    return want == have


def unsupported_keys(m: MachineProtocol | None) -> frozenset:
    return frozenset(k for cap, keys in FEATURE_KEYS.items()
                     if m is None or not m.supports(cap) for k in keys)


# The profile keys of two capabilities whose ids aren't the key's own.
CHARGE_MODE_KEY = "charge_profile"          # charge_modes: the mode's id
CHARGE_LIMIT_KEY = "charge_threshold"       # charge_limit: percent

# Generic Linux, the same on every machine.
RAPL = "/sys/class/powercap/intel-rapl:0"   # the kernel names AMD's this way too
SUPPLIES = "/sys/class/power_supply"

# A sensor reading's unit, as the suffix its telemetry key carries.
UNIT_SUFFIX = {"°C": "_c", "RPM": "_rpm"}

# Readings that failed for a reason worth degrading over, never raising.
_READ_ERRORS = (MachineError, Unsupported, RuntimeError, OSError)


def read_text(path: str) -> str | None:
    """A sysfs file's contents, or None if it cannot be read.

    None, never "" and never 0: an unreadable fan tachometer and a stopped
    fan are the same number if you let them be, and a stopped fan is a real
    state. Callers decide what absence means; this does not decide for them.

    Public because eleven root scripts each wrote their own, with four
    different spellings and two different failure sentinels.
    """
    try:
        with open(path) as fh:
            return fh.read().strip()
    except OSError:
        return None


def read_int(path: str) -> int | None:
    """read_text parsed as an integer. Unparseable is None, not zero."""
    v = read_text(path)
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def power_supply(kind: str, root: str = SUPPLIES) -> str:
    """The first of this machine's own power supplies of `kind` ("Battery",
    "Mains"), by its type file: the names differ between machines (BAT0,
    BAT1, AC0, ADP1, ACAD). A wireless mouse's battery is a power_supply too,
    and says scope "Device"; those are skipped. A path that doesn't exist
    when there is none, so readings come back None rather than raising."""
    try:
        names = sorted(os.listdir(root))
    except OSError:
        names = []
    for n in names:
        d = os.path.join(root, n)
        if read_text(os.path.join(d, "type")) == kind \
                and read_text(os.path.join(d, "scope")) != "Device":
            return d
    return os.path.join(root, f"no-{kind.lower()}")


def battery_text(name: str, base: str | None = None) -> str | None:
    """A file under the battery's power_supply directory."""
    return read_text(os.path.join(base or power_supply("Battery"), name))


def battery_int(name: str, base: str | None = None) -> int | None:
    return read_int(os.path.join(base or power_supply("Battery"), name))


# The private spelling the package already used. Kept so internal callers
# do not churn; new code should use read_text.
_read = read_text


def device_info(dmi: str = "/sys/class/dmi/id") -> dict:
    """What this is running on, for the UI's title bar. Read, never assumed:
    each field is None when the firmware does not report it."""
    def r(name: str) -> str | None:
        v = _read(os.path.join(dmi, name))
        return v or None
    return {"model": r("product_sku") or r("product_name"),
            "ec_firmware": r("ec_firmware_release"),
            "bios": r("bios_version"),
            "kernel": os.uname().release}


def reader(capability: str):
    """What to read `capability` from: the machine, or -- unidentified --
    its chassis's driver. None when neither has it now."""
    m = machine.get()
    if m is not None:
        return m if m.supports(capability) else None
    d = machine.driver()
    return d if d is not None and d.offers(capability) else None


def driver_bound() -> bool:
    """The chassis's kernel driver is bound. False without one."""
    d = machine.driver()
    return d is not None and d.bound()


def _apply_groups(m: MachineProtocol, desired: dict, actual: dict,
                 previous: dict | None, stale: bool,
                 dry_run: bool, *,
                 fan_guard: Callable[[], AbstractContextManager] = nullcontext
                 ) -> list[Change]:
    """Write what fan boost and the GROUPS ask of `m`, after the mode.
    `stale`: the mode was just written, so `actual` may no longer hold.

    Fan boost first: on some machines it lives in the mode's own register,
    and writing that can make the firmware put back what the groups below
    set, as a mode change does. For the same reason anything written after
    a boost change or a release is written whatever `actual` says.
    `fan_guard`: what the fan curves' writes and release run inside."""
    out: list[Change] = []
    fan_keys = (GROUP["fan_curve"].switch, *GROUP["fan_curve"].keys)

    def write(key, fn, *args, was=None):
        ch = Change(key, actual.get(key) if was is None else was, desired.get(key))
        if not dry_run:
            try:
                with fan_guard() if key in fan_keys else nullcontext():
                    fn(*args)
            except (MachineError, Unsupported, RuntimeError, OSError,
                    ValueError) as e:
                ch.ok, ch.error = False, str(e)
        out.append(ch)

    def wanted(key) -> bool:
        v = desired.get(key)
        return v is not None and (stale or key not in actual
                                  or not same(v, actual[key]))

    if m.supports("fan_boost") and wanted("fan_boost"):
        write("fan_boost", m.set_fan_boost, bool(desired["fan_boost"]))
        stale = stale or ("fan_boost" in actual and out[-1].ok and not dry_run)

    for g in GROUPS:
        if not m.supports(g.capability):
            continue
        if is_system(g, desired):
            # Released only on the change itself, and only when the
            # switch is in this request: a request about something else
            # says nothing about the group.
            if previous is not None and g.switch in desired \
                    and not is_system(g, previous):
                write(g.switch, getattr(m, g.release), was=False)
                stale = stale or (out[-1].ok and not dry_run)
            continue
        if g.capability == "cpu_power":
            if wanted("cpu_power_w"):
                try:
                    ids = {lim.id for lim in m.cpu_power().limits}
                    watts = {k: int(v) for k, v in desired["cpu_power_w"].items()
                             if k in ids}
                except (AttributeError, TypeError, ValueError, *_READ_ERRORS) as e:
                    out.append(Change("cpu_power_w", None, desired["cpu_power_w"],
                                      ok=False, error=f"not written: {e}"))
                    continue
                write("cpu_power_w", m.set_cpu_power, watts)
        elif g.capability == "gpu_power":
            if wanted("gpu_ctgp_offset"):
                write("gpu_ctgp_offset",
                      lambda: m.set_gpu_power(int(desired["gpu_ctgp_offset"])))
        elif g.capability == "cpu_freq":
            if wanted("cpu_freq_mhz"):
                write("cpu_freq_mhz", m.set_cpu_freq, desired["cpu_freq_mhz"])
        elif g.capability == "fan_curve":
            try:
                spec = m.fan_curves()
            except _READ_ERRORS as e:
                out.append(Change("fan_curve_system", None, False, ok=False,
                                  error=f"not written: {e}"))
                continue
            keys = [f"fan_curve_{f}" for f in spec.fans]
            if not any(wanted(k) for k in keys):
                continue
            missing = [k for k in keys if desired.get(k) is None]
            if missing:
                out.append(Change(keys[0], None, None, ok=False,
                                  error="a curve for every fan is needed: "
                                        "missing " + ", ".join(missing)))
                continue
            try:
                curves = {f: fans.check(desired[k], spec, f)
                          for f, k in zip(spec.fans, keys)}
            except fans.CurveError as e:
                out.append(Change(keys[0], actual.get(keys[0]), desired[keys[0]],
                                  ok=False, error=f"{e}; nothing was written"))
                continue
            write(keys[0], m.set_fan_curves, curves)
            done = out[-1]       # one write for every fan: one outcome
            out.extend(Change(k, actual.get(k), desired[k], done.ok, done.error)
                       for k in keys[1:])
    return out


def _driver_unbound(m: MachineProtocol, desired: dict) -> Change | None:
    """What the driver provides needs it bound: one clear cause, if
    `desired` names any of it, beats a failed write per setting."""
    d = m.data.driver
    if d is None or d.bound():
        return None
    mine = {CHARGE_MODE_KEY, CHARGE_LIMIT_KEY} | {t.id for t in d.known_toggles()}
    named = sorted(k for k in desired if k in mine and desired[k] is not None)
    if not named:
        return None
    return Change(d.module, "not bound", "required", ok=False,
                  error="module not loaded -- nothing it provides was "
                        "written: " + ", ".join(named))


class Hardware:
    def __init__(self):
        self._energy = None          # (microjoules, monotonic seconds)
        self._coulomb = None         # running charge integral, see _coulomb_step
        self.fan_state = FanState()  # whether the fan curves can be read now
        self._cpu = CpuLoad()        # load needs the reading before
        self.tools = tools.ToolRuns()  # a preset's tools, and how each last went

    # -- availability ------------------------------------------------------

    @staticmethod
    def driver_bound() -> bool:
        return driver_bound()

    def status(self) -> dict:
        d = machine.current()
        return {
            "driver_loaded": driver_bound(),
            "hwmon": reader("sensors") is not None,
            "battery": os.path.isdir(power_supply("Battery")),
            # Whether the machine's own hardware can be driven at all. The
            # keys keep their old names for the UI until its split (step 6).
            "ec_available": d.machine is not None,
            "ec_error": None if d.machine is not None else d.why,
            "device": device_info(),
            "machine": machine.summary(),
            # The shape the UI's banners read until the UI split (step 6).
            "model": machine.legacy_summary(),
            "charge_modes": self._charge_modes(),
            "toggles": self._toggles(),
        }

    def charge_stop(self, profile: dict) -> int:
        """Where charging stops, in percent: the limit saved, else the saved
        charge mode's where known, else full."""
        if profile.get(CHARGE_LIMIT_KEY):
            return int(profile[CHARGE_LIMIT_KEY])
        mode = profile.get(CHARGE_MODE_KEY)
        limits = [c["limit_pct"] for c in self._charge_modes() if c["id"] == mode]
        return limits[0] if limits and limits[0] else 100

    @staticmethod
    def _charge_modes() -> list[dict]:
        """Each charging mode, with the charge it stops at where known."""
        src = reader("charge_modes")
        if src is None:
            return []
        try:
            return [asdict(c) for c in src.charge_modes()]
        except _READ_ERRORS:
            return []

    @staticmethod
    def _toggles() -> list[dict]:
        """The on/off settings this machine has, as its driver names them."""
        src = reader("toggles")
        if src is None:
            return []
        try:
            return [asdict(t) for t in src.toggles()]
        except _READ_ERRORS:
            return []

    # -- telemetry (read-only, safe without root) --------------------------

    def package_watts(self) -> float | None:
        """True package draw, by differentiating the RAPL energy counter.

        Deliberately not constraint_*_power_limit_uw: those report the MSR
        values, while a laptop's EC may enforce its own envelope outside the
        MSR path, so the limit fields can be actively misleading. The energy
        counter is the only honest source.
        """
        raw = _read(f"{RAPL}/energy_uj")
        if raw is None:
            return None
        try:
            uj, now = int(raw), time.monotonic()
        except ValueError:
            return None

        prev, self._energy = self._energy, (uj, now)
        if prev is None:
            return None
        d_uj, d_t = uj - prev[0], now - prev[1]
        if d_t <= 0:
            return None
        if d_uj < 0:                                  # counter wrapped
            wrap = _read(f"{RAPL}/max_energy_range_uj")
            try:
                d_uj += int(wrap)
            except (TypeError, ValueError):
                return None
        return round(d_uj / 1e6 / d_t, 1)

    def telemetry(self) -> dict:
        """Every reading: the kernel's and the EC's."""
        return {**self.kernel_telemetry(), **self.ec_telemetry()}

    def kernel_telemetry(self) -> dict:
        """What the kernel counts, at no cost to the EC: package power (RAPL)
        and the CPU's load and clock."""
        return {"package_w": self.package_watts(), **asdict(self._cpu.read())}

    def ec_telemetry(self) -> dict:
        """What the EC answers, each read costing it time: the sensors
        (temperatures, fans) and the battery (ACPI asks the EC)."""
        out: dict = {}
        src = reader("sensors")
        if src is not None:
            try:
                for r in src.sensors():
                    out[r.id + UNIT_SUFFIX.get(r.unit, "")] = r.value
            except _READ_ERRORS:
                pass                 # degrade the reading, never the request

        bat = power_supply("Battery")
        for key, f, scale in (("capacity_pct", "capacity", 1),
                              ("charge_now_mah", "charge_now", 1000),
                              ("charge_full_mah", "charge_full", 1000),
                              ("charge_full_design_mah", "charge_full_design", 1000),
                              ("current_ma", "current_now", 1000),
                              ("voltage_mv", "voltage_now", 1000),
                              ("voltage_design_mv", "voltage_min_design", 1000)):
            v = _read(os.path.join(bat, f))
            out[key] = int(v) // scale if v else None
        out["status"] = _read(os.path.join(bat, "status"))
        out["ac_online"] = _read(os.path.join(power_supply("Mains"), "online")) == "1"
        if out.get("voltage_mv"):
            out["volts_per_cell"] = round(out["voltage_mv"] / 1000 / 4, 3)
        out.update(self._coulomb_step(out))
        return out

    # -- what the battery is actually doing --------------------------------
    #
    # Everything sysfs reports about charge is derived from one number.
    # charge_now is capacity x (charge_full / 100), charge_full is a figure
    # the pack never reaches, and after a charge terminates the percentage
    # keeps climbing with no current flowing -- 640 mAh of it, measured, in
    # ninety seconds.
    #
    # current_now is the only independent measurement. Integrating it gives
    # the charge that actually moved, and comparing that against the change
    # in charge_now gives the gap, live, instead of after the fact in a CSV.
    # On one machine a full discharge came out at 0.786.

    COULOMB_MAX_GAP_S = 300        # a suspend or a stalled poll ends the leg

    def _coulomb_step(self, t: dict) -> dict:
        """Accumulate real charge since the last direction change."""
        ma, status = t.get("current_ma"), t.get("status")
        reported = t.get("charge_now_mah")
        if ma is None or reported is None:
            return {}
        leg = ("charge" if status == "Charging"
               else "discharge" if status == "Discharging" else "idle")
        now = time.monotonic()
        st = self._coulomb

        if st is None or st["leg"] != leg:
            # A new leg. Nothing integrated yet, so report nothing rather
            # than a ratio built from one sample.
            self._coulomb = st = {"leg": leg, "t": now, "ma": ma,
                                  "mah": 0.0, "from_reported": reported}
        else:
            dt = now - st["t"]
            if 0 < dt <= self.COULOMB_MAX_GAP_S:
                st["mah"] += (st["ma"] + ma) / 2 * dt / 3600
            st["t"], st["ma"] = now, ma

        measured = st["mah"]
        claimed = abs(reported - st["from_reported"])
        out = {"coulomb_leg": leg,
               "coulomb_measured_mah": round(measured, 1),
               "coulomb_claimed_mah": claimed,
               # Only once there is enough of both to divide meaningfully.
               "coulomb_ratio": (round(measured / claimed, 3)
                                 if claimed >= 64 and measured > 0 else None)}

        # The seam itself: the OS says charge is moving and no current is.
        out["fabricating"] = bool(
            leg != "idle" and ma == 0 and claimed > 0)
        return out

    # -- persistent settings: read actual state ----------------------------

    def read_state(self) -> dict:
        """Actual hardware state. This -- not a config file -- is the truth.

        A key is present only when this machine has the setting: absent
        hardware is neither drift nor a failed write."""
        state: dict = {}

        src = reader("charge_modes")
        if src is not None:
            try:
                state[CHARGE_MODE_KEY] = src.current_charge_mode()
            except _READ_ERRORS:
                state[CHARGE_MODE_KEY] = None
        src = reader("charge_limit")
        if src is not None:
            try:
                state[CHARGE_LIMIT_KEY] = src.charge_limit()
            except _READ_ERRORS:
                state[CHARGE_LIMIT_KEY] = None
        src = reader("toggles")
        if src is not None:
            try:
                for t in src.toggles():
                    state[t.id] = src.toggle(t.id)
            except _READ_ERRORS:
                pass

        # Firmware GPU mode. Read from the EFI variables rather than stored
        # intent -- and separately from the live PCI topology, so "written but
        # not yet rebooted" is visible instead of looking like a failure.
        m = machine.get()
        gm = gpumode.status(m)
        state["gpu_mode"] = gm.get("mode")
        state["gpu_mode_supported"] = gm.get("supported", False)
        state["gpu_reboot_pending"] = gm.get("reboot_pending", False)

        # The machine's own performance mode, as its class reads it.
        if m is not None and m.supports("modes"):
            try:
                state["native_mode"] = m.current_mode()
            except _READ_ERRORS:
                pass                 # degrade the reading, never the request
        if m is not None:
            state.update(self._read_groups(m))
        return state

    def _read_groups(self, m: MachineProtocol) -> dict:
        """Fan boost and what the GROUPS hold now. A value that can't be
        read back (CPU limits on a machine whose SMU won't say) is absent,
        not None: None means "the firmware's own". So are the fan curves
        while they're being read or written (self.fan_state): nothing waits
        on that, and an absent key is neither drift nor in force."""
        out: dict = {}
        if m.supports("fan_boost"):
            try:
                out["fan_boost"] = m.fan_boost()
            except _READ_ERRORS:
                out["fan_boost"] = None
        if m.supports("cpu_power"):
            try:
                if m.cpu_power().readable:
                    out["cpu_power_w"] = m.current_cpu_power()
            except _READ_ERRORS:
                pass
        if m.supports("gpu_power"):
            try:
                out["gpu_ctgp_offset"] = m.current_gpu_power()
            except _READ_ERRORS:
                pass
        if m.supports("cpu_freq"):
            try:
                out["cpu_freq_mhz"] = m.current_cpu_freq()
            except _READ_ERRORS:
                pass
        if m.supports("fan_curve") and self.fan_state.readable():
            try:
                cur = m.current_fan_curves()
                for fan in m.fan_curves().fans:
                    pts = (cur or {}).get(fan)
                    out[f"fan_curve_{fan}"] = fans.as_lists(pts) if pts else None
            except _READ_ERRORS:
                pass
        return out

    # -- apply -------------------------------------------------------------

    def normalize(self, desired: dict) -> dict:
        """Snap a settings dict to values the hardware can actually hold.

        Intent that the hardware cannot express is permanent phantom drift:
        read_state() reports what the hardware holds, drift() compares it
        against the request, and no amount of re-applying makes them agree.
        No capability needs snapping today; this is where one would, so that
        writing, comparing and persisting all see the same value.
        """
        return dict(desired)

    def apply(self, desired: dict, dry_run: bool = False,
              previous: dict | None = None) -> list[Change]:
        """Reconcile hardware to `desired`. Only differences are written.

        `previous` is the saved profile `desired` replaces, when it's a
        change of intent: a group switched from the user's back to the
        system's in that change is released, once. Without it (a boot, a
        resume, Re-apply) nothing is released: a group that's the system's
        is left to whatever is driving it."""
        changes: list[Change] = []
        # Controls this machine does not have are dropped before anything else
        # sees them -- one machine's saved PL1 means nothing to another.
        m = machine.get()
        desired = {k: v for k, v in self.normalize(desired).items()
                   if k not in unsupported_keys(m)}
        actual = self.read_state()

        def differs(key):
            return key in desired and desired[key] is not None \
                and desired[key] != actual.get(key)

        def write(key, fn, *args):
            ch = Change(key, actual.get(key), desired[key])
            if not dry_run:
                try:
                    fn(*args)
                except (MachineError, Unsupported, RuntimeError, OSError,
                        ValueError) as e:
                    ch.ok, ch.error = False, str(e)
            changes.append(ch)

        if m is None:
            # Nothing is written to a machine that isn't identified. Said
            # once, with the reason, rather than once per setting.
            wanted = sorted(k for k in desired
                            if k in actual and differs(k))
            if wanted:
                changes.append(Change(
                    "machine", "unidentified", "required", ok=False,
                    error=f"{machine.current().why} -- {len(wanted)} setting(s) "
                          f"not written: {', '.join(wanted)}"))
            return changes

        unbound = _driver_unbound(m, desired)
        if unbound is not None:
            changes.append(unbound)

        # 0. Native performance mode, before anything it owns.
        #
        #    A native mode owns the power limits and the fan tables. Keys for
        #    those are not merely redundant beside one, they contradict it:
        #    left in `desired`, the next reconcile would take the machine
        #    back into custom control with nothing in the UI explaining why
        #    the mode did not stick.
        want_native = desired.get("native_mode")
        mode_written = False
        if want_native:
            for k in NATIVE_OWNED:
                desired.pop(k, None)
            if want_native != actual.get("native_mode"):
                write("native_mode", m.apply_mode, want_native)
                mode_written = changes[-1].ok

        # 0a. The tools the user chose (config/app.yaml's only), after the
        #     mode (which may reset what they set) and before the app's
        #     overrides, which have the last word. Run every time they're
        #     applied: nothing reads them back.
        changes.extend(self.tools.run_all(desired, dry_run))

        # 0b. What sits on top of the mode. A mode change may reset any of
        #     it (the firmware sets its own limits with the mode), so after
        #     one the user's values are written again whatever was read.
        changes.extend(_apply_groups(m, desired, actual, previous,
                                     mode_written, dry_run,
                                     fan_guard=self.fan_state.writing))

        # 1. Battery.
        if differs(CHARGE_MODE_KEY) and m.supports("charge_modes"):
            write(CHARGE_MODE_KEY, m.set_charge_mode, desired[CHARGE_MODE_KEY])
        if differs(CHARGE_LIMIT_KEY) and m.supports("charge_limit"):
            write(CHARGE_LIMIT_KEY, m.set_charge_limit, int(desired[CHARGE_LIMIT_KEY]))

        # 2. Toggles this machine has. Offs before ons: a driver may refuse
        #    two toggles on at once, and moving from one to the other must
        #    not trip over the one being left.
        if m.supports("toggles"):
            try:
                have = [t.id for t in m.toggles()]
            except _READ_ERRORS:
                have = []
            for t in sorted((t for t in have if differs(t)),
                            key=lambda t: bool(desired[t])):
                write(t, m.set_toggle, t, bool(desired[t]))

        return changes

    def drift(self, desired: dict, actual: dict | None = None) -> dict:
        """Settings where hardware disagrees with the saved profile.

        After a power cycle this is everything volatile -- which is exactly
        what the UI needs to surface rather than hide.

        `actual` lets a caller that has already read the state pass it in.
        /api/state used to read once for its own reply and again in here, so
        every poll paid for two full passes over the hardware -- and the two
        readings were taken at different moments, which is its own small lie
        when a value is moving.
        """
        if actual is None:
            actual = self.read_state()
        desired = {k: v for k, v in self.normalize(desired).items()
                   if k not in unsupported_keys(machine.get())}
        # The same keys apply() refuses to act on. Reporting drift that no
        # write will ever clear is how a banner becomes furniture, and then
        # stops being read when it matters.
        if desired.get("native_mode"):
            desired = {k: v for k, v in desired.items()
                       if k not in NATIVE_OWNED}
        # A group that's the system's is whatever the system (or other
        # software) makes it: not drift.
        for g in GROUPS:
            if is_system(g, desired):
                for k in g.keys:
                    desired.pop(k, None)
        # Only compare settings the hardware actually reports. A key this
        # machine lacks (a charge limit the driver doesn't offer, a toggle it
        # doesn't have, a key left by a rename) would otherwise show as
        # drift forever, since no write can ever make it match.
        return {k: {"desired": v, "actual": actual.get(k)}
                for k, v in desired.items()
                if v is not None and k in actual and not same(v, actual[k])}
