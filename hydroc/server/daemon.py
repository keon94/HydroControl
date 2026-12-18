# SPDX-License-Identifier: MIT
"""
hydroc.server.daemon — everything this process runs, in one object.

The routes reach the hardware, the saved profile and the services through
a Daemon (app.state.daemon), never through module globals: a test builds
one around a stand-in machine and an in-memory profile, and the process
builds exactly one.
"""

from __future__ import annotations

import dataclasses
import hashlib
import logging
import os
from collections.abc import Callable

from hydroc.apply import ApplyService, apply_saved
from hydroc.battery import dimming, estimate, powersaver
from hydroc.battery import events as battery_events
from hydroc.battery.estimate import ChargeEstimator, ChargeSamples
from hydroc.battery.watcher import PowerWatcher
from hydroc.core import events, machine, profile_store
from hydroc.core.gate import FirmwareGate
from hydroc.core.hardware import Hardware
from hydroc.core.models import ProfileRefs
from hydroc.core.services import Services, Simple
from hydroc.fans.service import FanService
from hydroc.gpu import device as gpu_device
from hydroc.gpu.readings import GpuReadings
from hydroc.keyboard import lockkeys
from hydroc.lighting import rgb
from hydroc.lpp import events as lpp_events
from hydroc.lpp.profile_service import DockProfiles
from hydroc.lpp.service import DockService, saved_curves
from hydroc.performance import cooling as preset_cooling
from hydroc.performance import presets as preset_list
from hydroc.performance import tools
from hydroc.performance.button import ProfileButton
from hydroc.performance.service import PresetService
from hydroc.security import apitoken
from hydroc.support import monitoring
from hydroc.support.monitoring import MonitoringService
from hydroc.support.sampled import Sampled

log = logging.getLogger("hydroc.server")

# The page the daemon serves: ui/web/ in the checkout (or bundle) hydroc/ sits in.
UI_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "ui", "web")


def cooling_now() -> str:
    """The cooling in force: the dock's while it's connected, else air."""
    return lpp_events.cooling.state or lpp_events.AIR.id


def coolings() -> list:
    """Every cooling this machine can be in, as records: air, and its dock's."""
    return lpp_events.kinds(lpp_events.dock())


def _refs(key: str) -> ProfileRefs:
    """The presets, as what names a fan (key FAN) or dock (DOCK) profile."""
    return ProfileRefs(lambda p, name, c: preset_cooling.users(p, key, name, c),
                       lambda p, old, new, c: preset_cooling.renamed(p, key, old, new, c))


class UiBuild:
    """A fingerprint of the page served, so an open window can tell the
    page it runs is no longer the one served, and reload: a window open
    across an update otherwise runs the old page against the new daemon.
    Rehashed only when the file changes."""

    def __init__(self, ui_dir: str) -> None:
        self._path = os.path.join(ui_dir, "index.html")
        self._key: tuple | None = None
        self._build: str | None = None

    def get(self) -> str | None:
        try:
            st = os.stat(self._path)
            key = (st.st_mtime_ns, st.st_size)
            if key != self._key:
                with open(self._path, "rb") as fh:
                    self._build = hashlib.sha256(fh.read()).hexdigest()[:16]
                self._key = key
            return self._build
        except OSError:
            return None


def _kbd_set(n: int) -> None:
    r = rgb.set_brightness(n)
    if not r.get("ok"):
        raise OSError(r.get("error") or "keyboard brightness write failed")


class Daemon:
    """The hardware, the saved profile, and every service this process
    runs. Each part can be given (a test's stand-in); the rest are built."""

    def __init__(self, *, hw: Hardware | None = None,
                 profiles: profile_store.ProfileStore | None = None,
                 gate: FirmwareGate | None = None, ui_dir: str = UI_DIR,
                 cooling: Callable[[], str] = cooling_now,
                 kinds: Callable[[], list] = coolings) -> None:
        self.hw = hw or Hardware()
        self.profiles = profiles or profile_store.open_profile_store()
        self.gate = gate or FirmwareGate(machine.current)
        self.ui_dir = ui_dir
        self.ui = UiBuild(ui_dir)
        self.cooling_now, self.coolings = cooling, kinds
        self.tokens = apitoken.TokenKeeper()
        self.dock = DockService()
        self.fans = FanService(hw=self.hw, load=self.load, update=self.update,
                               cooling_now=cooling, coolings=kinds,
                               refs=_refs(preset_list.FAN))
        self.dock_profiles = DockProfiles(adapter=lpp_events.dock, load=self.load,
                                          update=self.update, send=self.lpp,
                                          refs=_refs(preset_list.DOCK))
        self.presets = PresetService(hw=self.hw, load=self.load, update=self.update,
                                     fans=self.fans, dock=self.dock_profiles,
                                     cooling_now=cooling, coolings=kinds,
                                     power_now=lambda: battery_events.power_source.state)
        self.button = ProfileButton(self.presets.cycle)
        self.sessions = lockkeys.SessionWatcher(lambda: self.load()[0])
        self.light = dimming.BatteryLighting(rgb.keyboard_brightness, _kbd_set,
                                             rgb.apply_chinbar_profile)
        self.power = PowerWatcher(light=self.light, saver=powersaver.PowerSaver(),
                                  load=self.load, update=self.update)
        dgpu = gpu_device.find_dgpu()
        self.rtx = gpu_device.RtxWatch(dgpu)
        # The readings, shared by every window, each source at its own
        # interval (hydroc/support/monitoring.py). The GPU's apart: read only
        # while a page asks (?gpu=1), so a window showing none never queries it.
        self.kernel_telemetry = Sampled(self.hw.kernel_telemetry)
        self.ec_telemetry = Sampled(self.hw.ec_telemetry)
        self.charge = ChargeEstimator(samples=estimate.FALLBACK.default)
        self.charge_samples = ChargeSamples(estimator=self.charge, load=self.load,
                                            update=self.update)
        reader = GpuReadings(dgpu)
        self.gpu_telemetry = Sampled(lambda: dataclasses.asdict(reader.read()))
        self.monitoring = MonitoringService(
            load=self.load, update=self.update,
            samplers={monitoring.EC: [self.ec_telemetry],
                      monitoring.KERNEL: [self.kernel_telemetry, self.gpu_telemetry]})
        self.services = Services()

    def load(self) -> tuple[dict, str | None]:
        """The saved profile, and where it came from."""
        return self.profiles.load()

    def save(self, profile: dict) -> str:
        """Keep the profile whole; where it went."""
        return self.profiles.save(profile)

    def update(self, change: Callable[[dict], dict]) -> str:
        """Change the saved profile in one step, nothing else writing in
        between (ProfileStore.update); where it's kept."""
        return self.profiles.update(change)

    def readings(self, *, gpu: bool = False) -> dict:
        """The kernel's and the EC's readings, each as fresh as its interval,
        and the GPU's own when asked; with the power source, and the
        battery's charge and rate carried forward between the EC's steps."""
        ec = self.ec_telemetry.get() or {}
        return {**(self.kernel_telemetry.get() or {}), **ec,
                **(self.gpu_telemetry.get() if gpu else {}),
                **self.charge.observe(ec).telemetry(),
                "power_source": battery_events.power_source.state}

    def lpp(self, request: dict, timeout: float = 12.0) -> dict:
        """One request to the dock's link. With no link (no dock in config/,
        no bleak, turned off), "running": False and why."""
        return self.dock.call(request, timeout)

    # -- what runs -----------------------------------------------------------

    def add_services(self) -> None:
        """Everything this process runs, in the order it starts. What
        subscribes to the events hub comes before it, so it's subscribed
        when the hub first reads."""
        hub = events.hub
        self.services.add(
            Simple("profile-upgrade", self._upgrade),
            Simple("fan-curves", self._watch_fan_curves),
            ApplyService(hub, self._apply_saved),
            Simple("tokens", self.tokens.start, self.tokens.stop),
            Simple("profile-button", self.button.start, self.button.stop),
            Simple("lock-keys", self.sessions.start, self.sessions.stop),
            Simple("presets", self._subscribe),
            Simple("power", self.power.start),
            Simple("monitoring", self.monitoring.start),
            Simple("charge_samples", self.charge_samples.start),
            self.dock,
            Simple("events", hub.start, hub._stop_monitor, hub.status),
        )

    def _upgrade(self) -> None:
        """The saved profile as kept before presets named what cools,
        upgraded once, before anything reads it (preset_cooling.upgrade);
        and with tools as they're kept now (tools.upgrade). First the file
        it was kept in before the store, taken in once."""
        if self.profiles.adopt_legacy():
            log.info("profile taken into %s", self.profiles.where)
        profile, _ = self.load()
        if self._upgraded(profile, []) == profile:
            return                               # nothing to upgrade: nothing written
        notes: list[str] = []
        self.update(lambda p: self._upgraded(p, notes))
        for note in notes:
            log.warning("profile upgraded: %s", note)

    def _upgraded(self, profile: dict, notes: list[str]) -> dict:
        """`profile` upgraded, with a note in `notes` for each step taken."""
        adapter = lpp_events.dock()
        out = preset_cooling.upgrade(
            profile, [k.id for k in self.coolings()], adapter=adapter,
            dock_now=saved_curves(adapter) if adapter is not None else None)
        if out != profile:
            notes.append("fan profiles by cooling, presets name them")
        kept = tools.upgrade(out)
        if kept is not out:
            notes.append("shell scripts dropped, tools kept as lists")
        return kept

    def _apply_saved(self, reason: str):
        """The saved profile into the hardware, through this process's own
        Hardware, so it takes the same EC lock as everything else here."""
        profile, src = self.load()
        return apply_saved(self.hw, profile, src, reason)

    def _subscribe(self) -> None:
        """What the presets follow: the cooling and the power source."""
        events.hub.add(battery_events.power_source, lpp_events.cooling)
        lpp_events.cooling.subscribe(
            lambda t: t.now is not None and self.presets.follow_cooling(t.was, t.now, t.cause))
        battery_events.power_source.subscribe(
            lambda t: self.presets.follow_power(t.was, t.now, t.cause))
        # At start: a power source that changed while the service was off,
        # then what's running moved to the cooling in force.
        events.hub.on_start(lambda: self.presets.follow_power(
            None, battery_events.power_source.state))
        events.hub.on_start(lambda: self.presets.follow_cooling(None, self.cooling_now()))

    def _watch_fan_curves(self) -> None:
        """Read the machine's fan curves on the hub's worker at start and on
        waking, ahead of the saved settings being put back. No request
        waits on that read: until it's done the curves are "reading"."""
        m = machine.get()
        if m is not None and m.supports("fan_curve"):
            self.hw.fan_state.watch(events.hub, m.current_fan_curves)
