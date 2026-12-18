# SPDX-License-Identifier: MIT
"""The LPP dock's service and its curves: the system's sends nothing, a curve sends
what it says as the temperature moves, and intent survives a restart.
Against a stand-in dock: no Bluetooth."""

import asyncio
from asyncio import tasks
import json
import os
import tempfile
import unittest
from unittest import mock

from vendors.models import Cooling, DockLight, DockLightEffect, DockStep, Reading
from vendors.protocols import DockAdapter

from hydroc.lpp import service as daemon
from hydroc.storage.jsonfile import JsonFileSection

MODES = ("low", "medium", "high", "max")
FAN = {"points": [[30, 20], [50, 40], [70, 80]], "hysteresis_c": 3}
PUMP = {"points": [[30, "low"], [60, "high"]], "hysteresis_c": 3}


class StubDock(DockAdapter):
    name = "Chiller"
    cooling = Cooling("water", "Water", "💧")
    tx_uuid = rx_uuid = ""
    fan_range = (0, 100)
    pump_modes = MODES
    pump_volts = {}
    default_fan, default_pump = 60, "medium"
    light_effects = (DockLightEffect("static", "Static"), DockLightEffect("rainbow", "Rainbow", True))
    default_light = DockLight("static", "#00B8FF")

    def light_effects_of(self, unit):
        return self.light_effects if unit else self.light_effects[:1]

    def light_frames(self, light, unit):
        if light.effect not in (None, *(e.name for e in self.light_effects_of(unit))):
            raise ValueError(light.effect)
        return (f"light {light.effect or 'off'} {light.color}".encode(),)

    def fan_frame(self, speed):
        if not 0 <= speed <= 100:
            raise ValueError(speed)
        return f"fan {speed}".encode()

    def pump_frame(self, mode):
        return f"pump {mode}".encode()

    def status_frame(self):
        return b"status"

    def init_frames(self):
        return ()

    def pump_mode_of(self, code):
        return {2: "low"}.get(code)


class Sensors:
    def __init__(self):
        self.cpu, self.gpu = 40.0, 45.0

    def sensors(self):
        return [Reading("cpu_temp", "CPU", "°C", self.cpu),
                Reading("gpu_temp", "GPU", "°C", self.gpu)]


class Base(unittest.TestCase):

    def setUp(self):
        d = tempfile.mkdtemp()
        self.state = os.path.join(d, "lpp.json")
        p = mock.patch.object(daemon, "open_state", lambda: JsonFileSection(self.state))
        p.start()
        self.addCleanup(p.stop)
        self.temps = Sensors()
        p = mock.patch.object(daemon, "reader", lambda cap: self.temps)
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(daemon, "log", lambda msg: None)
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(daemon.asyncio, "sleep", self._nosleep)
        p.start()
        self.addCleanup(p.stop)

    @staticmethod
    async def _nosleep(_s):
        return None

    def link(self, saved=None):
        if saved is not None:
            with open(self.state, "w") as fh:
                json.dump(saved, fh)
        dock = daemon.DockLink(StubDock())
        dock.unit = dock.unit or "Chiller Mk2"
        dock.sent = []

        async def send(frame):
            dock.sent.append(frame.decode())
            return True
        dock.send = send
        dock.connected = True
        return dock

    def go(self, coro):
        return asyncio.run(coro)


class SystemsTest(Base):

    def test_nothing_is_sent(self):
        d = self.link()
        self.go(d.reapply())
        self.go(d.follow())
        self.assertEqual(d.sent, [])
        self.assertEqual((d.fan, d.pump), (60, "medium"))

    def test_handing_one_back_sends_its_default_once(self):
        d = self.link({"fan_curve": FAN})
        self.go(d.set_curves({"fan": None}))
        self.assertEqual(d.sent, ["fan 60"])
        self.assertIsNone(d.curves.fan)


class CurveTest(Base):

    def test_on_connect_what_the_curve_says_is_sent(self):
        d = self.link({"fan_curve": FAN, "pump_curve": PUMP})
        self.go(d.reapply())
        self.assertEqual(d.sent, ["fan 35", "pump low"])      # 45 °C, the hotter

    def test_only_a_change_is_sent(self):
        d = self.link({"fan_curve": FAN, "pump_curve": PUMP})
        self.go(d.reapply())
        d.sent.clear()
        self.go(d.follow())
        self.assertEqual(d.sent, [])
        self.temps.gpu = 65.0
        self.go(d.follow())
        self.assertEqual(d.sent, ["fan 70", "pump high"])

    def test_falls_back_only_past_the_hysteresis(self):
        d = self.link({"fan_curve": FAN})
        self.temps.gpu = 50.0
        self.go(d.reapply())
        d.sent.clear()
        self.temps.gpu = 48.0
        self.go(d.follow())
        self.assertEqual(d.sent, [])
        self.temps.gpu = 45.0
        self.go(d.follow())
        self.assertEqual(d.sent, ["fan 38"])                 # read at 48

    def test_no_temperature_leaves_the_dock_as_it_is(self):
        d = self.link({"fan_curve": FAN})
        self.temps.cpu = self.temps.gpu = None
        self.go(d.reapply())
        self.assertEqual(d.sent, [])
        self.assertIn("neither", d.temp_error)

    def test_setting_a_curve_puts_it_in_force_and_saves_it(self):
        d = self.link()
        self.go(d.set_curves({"pump": PUMP}))
        self.assertEqual(d.sent, ["pump low"])
        with open(self.state) as fh:
            self.assertEqual(json.load(fh)["pump_curve"], PUMP)

    def test_a_bad_curve_changes_nothing(self):
        d = self.link({"fan_curve": FAN})
        with self.assertRaises(daemon.curves.CurveError):
            self.go(d.set_curves({"fan": [[10, 20]], "pump": PUMP}))
        self.assertIsNone(d.curves.pump)
        self.assertEqual(d.sent, [])

    def test_set_while_disconnected_is_kept_for_the_connect(self):
        d = self.link()
        d.connected = False
        self.go(d.set_curves({"fan": FAN}))
        self.assertEqual(d.sent, [])
        d.connected = True
        self.go(d.reapply())
        self.assertEqual(d.sent, ["fan 35"])


class OffDock(StubDock):
    pump_modes = ("off",) + MODES
    pump_off = "off"


class PumpOffTest(Base):
    CURVE = {"points": [[30, "off"], [50, "low"]], "hysteresis_c": 3}

    def link(self, saved=None):
        d = super().link(saved)
        d.proto = OffDock()
        d.curves, _ = daemon.curves.from_state(
            saved or {}, (0, 100), OffDock.pump_modes, pump_off="off")
        return d

    def test_off_below_the_curve_turns_it_on(self):
        d = self.link({"pump_curve": self.CURVE})
        self.go(d.reapply())
        self.assertEqual(d.sent, ["pump off"])               # 45 °C

    def test_no_temperature_starts_a_stopped_pump(self):
        d = self.link({"pump_curve": self.CURVE})
        self.go(d.reapply())
        d.sent.clear()
        self.temps.cpu = self.temps.gpu = None
        self.go(d.follow())
        self.assertEqual(d.sent, ["pump medium"])
        self.temps.cpu, self.temps.gpu = 40.0, 45.0
        self.go(d.follow())
        self.assertEqual(d.sent, ["pump medium", "pump off"])   # the curve again

    def test_stopping_starts_a_stopped_pump(self):
        d = self.link({"pump_curve": self.CURVE})
        self.go(d.reapply())
        d.sent.clear()
        self.go(d.pump_on_if_off("stopping"))
        self.assertEqual(d.sent, ["pump medium"])

    def test_disconnecting_starts_a_stopped_pump(self):
        d = self.link({"pump_curve": self.CURVE})
        d.client = mock.AsyncMock()
        self.go(d.reapply())
        d.sent.clear()
        self.go(d.disconnect())
        self.assertEqual(d.sent, ["pump medium"])
        self.assertFalse(d.connected)

    def test_a_running_pump_is_left_alone(self):
        d = self.link({"pump_curve": self.CURVE})
        self.temps.gpu = 55.0
        self.go(d.reapply())
        d.sent.clear()
        self.go(d.pump_on_if_off("stopping"))
        self.assertEqual(d.sent, [])

    def test_an_off_curve_that_never_restarts_is_refused(self):
        out = self.go(daemon.dispatch(self.link(), {"op": "curves", "pump": [[30, "off"]]}))
        self.assertFalse(out["ok"])
        self.assertEqual(out["pump_off"], "off")


class StateTest(Base):

    def test_a_fixed_fan_and_pump_of_old_keep_the_dock_as_it_was(self):
        d = self.link({"fan": 25, "pump": "low", "address": "AA"})
        self.go(d.reapply())
        self.assertEqual(d.sent, ["fan 25", "pump low"])
        self.assertEqual(d.address, "AA")


class DispatchTest(Base):

    def test_curves_op(self):
        d = self.link()
        out = self.go(daemon.dispatch(d, {"op": "curves", "fan": FAN}))
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["fan_curve"], FAN)
        self.assertIsNone(out["pump_curve"])
        self.assertEqual(out["limits"]["temp_min_c"], 30)

    def test_refused_says_why(self):
        d = self.link()
        out = self.go(daemon.dispatch(d, {"op": "curves", "fan": [[30, 200]]}))
        self.assertFalse(out["ok"])
        self.assertIn("percent", out["error"])

    def test_nothing_to_set(self):
        out = self.go(daemon.dispatch(self.link(), {"op": "curves"}))
        self.assertFalse(out["ok"])


class LightTest(Base):
    """The light: the system's by default (nothing sent), else what the user
    asked for, kept across restarts and sent again on every connect."""

    def test_the_system_s_sends_nothing(self):
        d = self.link()
        self.go(d.reapply())
        self.assertEqual(d.sent, [])
        self.assertEqual(d.status()["light"], {"effect": "system"})

    def test_an_effect_is_sent_and_kept(self):
        d = self.link()
        self.go(d.set_light({"effect": "static", "color": "#ff0000"}))
        self.assertEqual(d.sent, ["light static #FF0000"])
        with open(self.state) as fh:
            self.assertEqual(json.load(fh)["light"], {"effect": "static", "color": "#FF0000"})

    def test_off(self):
        d = self.link()
        self.go(d.set_light({"effect": "off"}))
        self.assertEqual(d.sent, ["light off #000000"])
        self.assertEqual(d.status()["light"], {"effect": "off"})

    def test_handed_back_it_gets_the_default_once(self):
        d = self.link({"light": {"effect": "off"}})
        self.go(d.set_light({"effect": "system"}))
        self.go(d.set_light({"effect": "system"}))
        self.assertEqual(d.sent, ["light static #00B8FF"])

    def test_set_while_disconnected_is_sent_on_the_connect(self):
        d = self.link()
        d.connected = False
        self.go(d.set_light({"effect": "rainbow", "color": "#00ff00"}))
        self.assertEqual(d.sent, [])
        d.connected = True
        self.go(d.reapply())
        self.assertEqual(d.sent, ["light rainbow #00FF00"])

    def test_it_survives_a_restart(self):
        self.go(self.link().set_light({"effect": "rainbow", "color": "#123456"}))
        self.assertEqual(self.link().status()["light"], {"effect": "rainbow", "color": "#123456"})

    def test_a_saved_light_it_can_t_run_is_the_system_s(self):
        d = self.link({"light": {"effect": "spiral", "color": "#000000"}})
        self.assertIsNone(d.light)

    def test_refused_changes_nothing(self):
        d = self.link({"light": {"effect": "off"}})
        for req in ({"effect": "spiral"}, {"effect": "static", "color": "red"}, {}):
            with self.assertRaises(daemon.light.LightError):
                self.go(d.set_light(req))
        self.assertEqual(d.status()["light"], {"effect": "off"})
        self.assertEqual(d.sent, [])

    def test_status_says_what_it_may_be(self):
        st = self.link().status()
        self.assertEqual(st["light_effects"],
                         [{"name": "static", "label": "Static", "own_colors": False},
                          {"name": "rainbow", "label": "Rainbow", "own_colors": True}])
        self.assertEqual(st["light_default"], {"effect": "static", "color": "#00B8FF"})

    def test_a_unit_runs_only_its_own_effects(self):
        d = self.link()
        d.unit = ""                              # not yet seen
        self.assertEqual([e["name"] for e in d.status()["light_effects"]], ["static"])
        with self.assertRaises(daemon.light.LightError):
            self.go(d.set_light({"effect": "rainbow"}))

    def test_a_saved_effect_another_unit_lacks_is_logged_not_sent(self):
        d = self.link()
        self.go(d.set_light({"effect": "rainbow", "color": "#00ff00"}))
        d.sent.clear()
        d.unit = ""
        self.go(d.reapply())
        self.assertEqual(d.sent, [])

    def test_the_unit_is_kept_with_the_address(self):
        self.link({"unit": "Chiller Mk2", "address": "AA"})._save_state()
        with open(self.state) as fh:
            self.assertEqual(json.load(fh)["unit"], "Chiller Mk2")

    def test_the_unit_s_name_is_read_from_bluez(self):
        out = mock.Mock(stdout="Device AA\n\tName: CoolingSystem LCT22002\n\tAlias: x\n")
        with mock.patch.object(daemon.subprocess, "run", return_value=out):
            self.assertEqual(daemon.DockLink._unit_name("AA"), "CoolingSystem LCT22002")
        with mock.patch.object(daemon.subprocess, "run", side_effect=OSError):
            self.assertEqual(daemon.DockLink._unit_name("AA"), "")

    def test_dispatch(self):
        d = self.link()
        out = self.go(daemon.dispatch(d, {"op": "light", "effect": "static", "color": "#0000ff"}))
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["light"], {"effect": "static", "color": "#0000FF"})
        out = self.go(daemon.dispatch(d, {"op": "light", "effect": "spiral"}))
        self.assertFalse(out["ok"])
        self.assertIn("spiral", out["error"])


class FillDock(StubDock):
    def prime_steps(self):
        return (DockStep(b"fill on", 0.1), DockStep(b"pulse", 5.5), DockStep(b"rest", 2.5))

    def prime_end(self):
        return b"fill off"

    def flow_of(self, n):
        return {b"flowing": True, b"dry": False}.get(bytes(n))


class FillTest(Base):
    """The fill routine runs as a task; the curves stay quiet while it does,
    and take over again however it ends."""

    def link(self, saved=None):
        d = super().link(saved)
        d.proto = FillDock()
        return d

    def test_it_runs_then_leaves_fill_mode_and_the_curves_take_over(self):
        d = self.link({"fan_curve": FAN})

        async def run():
            self.assertIsNone(d.start_prime())
            self.assertIsNotNone(d.status()["priming"])
            await d._prime_task
        self.go(run())
        self.assertEqual(d.sent, ["fill on", "pulse", "rest", "fill off",
                                  "pump medium", "fan 60", "fan 35"])   # 45 °C on the curve
        self.assertIsNone(d.priming)

    def test_the_system_s_dock_is_left_at_the_connect_defaults(self):
        d = self.link()

        async def run():
            d.start_prime()
            await d._prime_task
        self.go(run())
        self.assertEqual(d.sent[-2:], ["pump medium", "fan 60"])
        self.assertEqual((d.fan, d.pump), (60, "medium"))

    def test_cancelled_it_still_leaves_fill_mode(self):
        d = self.link()
        gate, holding = asyncio.Event(), asyncio.Event()

        async def hold(_s):                       # the first hold never ends
            holding.set()
            await gate.wait()

        async def run():
            with mock.patch.object(daemon.asyncio, "sleep", hold):
                d.start_prime()
                await holding.wait()              # it sent the first frame
            self.assertTrue(await d.cancel_prime())
        self.go(run())
        self.assertEqual(d.sent[0], "fill on")
        self.assertIn("fill off", d.sent)
        self.assertNotIn("pulse", d.sent)
        self.assertIsNone(d.priming)

    def test_the_curves_send_nothing_while_it_runs(self):
        d = self.link({"fan_curve": FAN})
        d.priming = {"started": 0, "total_s": 8.1}
        self.go(d.follow(force=True))
        self.go(d.set_curves({"pump": PUMP}))
        self.assertEqual(d.sent, [])
        self.assertIsNotNone(d.curves.pump)       # kept, for when it ends

    def test_a_dropped_link_ends_it(self):
        d = self.link()
        sent = d.send

        async def drop(frame):
            await sent(frame)
            d.connected = False
            return False
        d.send = drop

        async def run():
            d.start_prime()
            await d._prime_task
        self.go(run())
        self.assertEqual(d.sent, ["fill on"])
        self.assertIsNone(d.priming)

    def test_refused_while_disconnected_running_or_without_a_routine(self):
        d = self.link()
        d.connected = False
        self.assertIn("connected", d.start_prime())
        d.connected = True
        d.priming = {"started": 0, "total_s": 1}
        self.assertIn("already", d.start_prime())
        plain = super().link()
        self.assertIn("no fill routine", plain.start_prime())
        self.assertFalse(plain.status()["can_prime"])

    def test_dispatch_starts_and_cancels(self):
        d = self.link()

        async def run():
            out = await daemon.dispatch(d, {"op": "prime"})
            self.assertTrue(out["ok"], out)
            self.assertTrue(out["can_prime"])
            self.assertEqual(out["priming"]["total_s"], 8.1)
            await d._prime_task
            out = await daemon.dispatch(d, {"op": "prime_cancel"})
            self.assertFalse(out["ok"])
        self.go(run())

    def test_the_flow_meter_is_read_from_what_the_dock_sends(self):
        d = self.link()
        msgs = []
        with mock.patch.object(daemon, "log", msgs.append):
            d._on_notify(None, bytearray(b"flowing"))
            d._on_notify(None, bytearray(b"flowing"))
            d._on_notify(None, bytearray(b"MCU F/W"))
            self.assertIs(d.status()["flow"], True)
            d._on_notify(None, bytearray(b"dry"))
        self.assertIs(d.flow, False)
        flows = [m for m in msgs if m.startswith("flow:")]
        self.assertEqual(len(flows), 2)           # each change once
        self.assertIn("NO coolant flow", flows[1])
        d._on_disconnect(None)
        self.assertIsNone(d.flow)


class CautionDock(StubDock):
    pump_caution = {"max": "12 V: sparingly."}


class CautionTest(Base):

    def test_a_curve_reaching_a_mode_with_a_caution_is_kept_and_logged(self):
        d = self.link()
        d.proto = CautionDock()
        msgs = []
        with mock.patch.object(daemon, "log", msgs.append):
            self.go(d.set_curves({"pump": {"points": [[30, "low"], [85, "max"]],
                                           "hysteresis_c": 3}}))
        self.assertEqual(d.curves.pump.points[-1].value, "max")
        self.assertIn("pump curve reaches max: 12 V: sparingly.", msgs)
        self.assertEqual(d.status()["pump_caution"], {"max": "12 V: sparingly."})


class LinkTest(Base):
    """What last night's logs showed: every report twice after a reconnect,
    and the fan and pump sent twice after each connect."""

    class Client:
        def __init__(self):
            self.handlers = []

        async def start_notify(self, _uuid, handler):
            self.handlers.append(handler)

    def test_an_older_connection_s_handler_is_ignored(self):
        d = self.link()
        heard = []
        d._on_notify = lambda s, data: heard.append(bytes(data))
        first, second = self.Client(), self.Client()
        d.client = first
        self.go(d._subscribe())
        d.client = second
        self.go(d._subscribe())
        for h in first.handlers + second.handlers:   # bleak calls both
            h(None, bytearray(b"report"))
        self.assertEqual(heard, [b"report"])

    def test_a_follow_waits_for_the_connect_sequence(self):
        d = self.link({"fan_curve": FAN, "pump_curve": PUMP})

        async def run():
            gate = asyncio.Event()
            real = d.send

            async def slow(frame):                # the sequence's sends take time
                await gate.wait()
                return await real(frame)
            d.send = slow
            seq = asyncio.create_task(d.reapply())
            again = asyncio.create_task(d.follow())
            for _ in range(5):                    # both run as far as they can
                await tasks.sleep(0)              # (asyncio.sleep is patched out)
            gate.set()
            await asyncio.gather(seq, again)
        self.go(run())
        self.assertEqual(d.sent, ["fan 35", "pump low"])   # once each

    def test_the_dock_s_other_reports_go_to_the_journal(self):
        d = self.link()
        msgs = []
        with mock.patch.object(daemon, "log", msgs.append):
            d._on_notify(None, bytearray(b"MCU F/W Version: 2.0.0.4"))
            d._on_notify(None, bytearray(b"\xfe\x99\x01\xef"))
        self.assertEqual(msgs, ["dock says: 'MCU F/W Version: 2.0.0.4'",
                                "dock says: fe 99 01 ef"])


class DockServiceTest(Base):
    """The link on its own thread and loop, reached through call()."""

    def setUp(self):
        super().setUp()
        self.env = mock.patch.dict(os.environ, {"HYDROC_LPP": ""})
        self.env.start()
        self.addCleanup(self.env.stop)
        p = mock.patch.object(daemon, "_log")
        p.start()
        self.addCleanup(p.stop)

    def machine(self, dock):
        p = mock.patch.object(daemon.machine, "peripherals",
                              return_value=mock.Mock(dock=dock))
        p.start()
        self.addCleanup(p.stop)

    def test_turned_off_starts_no_link(self):
        os.environ["HYDROC_LPP"] = "off"
        self.machine(StubDock())
        svc = daemon.DockService()
        svc.start()
        self.assertFalse(svc.linked)
        r = svc.call({"op": "status"})
        self.assertEqual((r["ok"], r["running"]), (False, False))
        self.assertIn("HYDROC_LPP", r["error"])

    def test_no_dock_in_config_starts_no_link(self):
        self.machine(None)
        svc = daemon.DockService()
        svc.start()
        self.assertFalse(svc.linked)
        self.assertIn("no dock", svc.call({"op": "status"})["error"])

    def test_calls_run_on_the_link_and_stop_ends_it(self):
        self.machine(StubDock())
        stopped = []

        async def idle(_dock):
            await asyncio.Event().wait()             # forever, until cancelled

        async def on_stop(why):
            stopped.append(why)

        with mock.patch.dict("sys.modules", {"bleak": mock.Mock()}), \
                mock.patch.object(daemon, "keepalive", idle), \
                mock.patch.object(daemon, "follow", idle):
            svc = daemon.DockService()
            svc.start()
            self.assertTrue(svc.linked)
            svc.dock.pump_on_if_off = on_stop
            r = svc.call({"op": "status"})
            self.assertTrue(r["running"])
            self.assertTrue(r["ok"])
            self.assertFalse(svc.status()["connected"])
            svc.stop()
        self.assertFalse(svc.linked)
        self.assertEqual(stopped, ["stopping"])      # the pump isn't left off
        self.assertFalse(svc.call({"op": "status"})["running"])


class HoldTest(Base):
    """Disconnect lets the dock go until the user connects it again."""

    def held_link(self, saved=None):
        d = self.link(saved)
        d.client = mock.AsyncMock()
        d.connects = 0

        async def connect():
            d.connects += 1
            d.connected = d.can_connect
            return d.connected
        d.connect = connect
        d.can_connect = True
        return d

    def test_disconnect_drops_the_link_and_saves_the_hold(self):
        d = self.held_link()
        out = self.go(daemon.dispatch(d, {"op": "disconnect"}))
        self.assertTrue(out["ok"])
        self.assertTrue(out["held"])
        self.assertFalse(out["present"])
        d.client.disconnect.assert_awaited_once()
        with open(self.state) as fh:
            self.assertTrue(json.load(fh)["held"])
        self.assertTrue(daemon.DockLink(StubDock()).held)      # across a restart

    def test_the_keepalive_waits_while_held_and_connect_lifts_it(self):
        d = self.held_link()
        self.go(d.disconnect())

        async def run():
            task = asyncio.create_task(daemon.keepalive(d))
            for _ in range(5):
                await asyncio.sleep(0)       # patched: yields once
            self.assertEqual(d.connects, 0)
            out = await daemon.dispatch(d, {"op": "reconnect"})
            task.cancel()
            return out
        out = self.go(run())
        self.assertTrue(out["ok"])
        self.assertFalse(out["held"])
        self.assertEqual(d.connects, 1)

    def test_a_failed_connect_still_lifts_the_hold(self):
        d = self.held_link({"held": True})
        d.can_connect = False
        out = self.go(daemon.dispatch(d, {"op": "reconnect"}))
        self.assertFalse(out["ok"])
        self.assertFalse(d.held)         # the keepalive goes on trying


if __name__ == "__main__":
    unittest.main()
