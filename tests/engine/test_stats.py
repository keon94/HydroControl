# SPDX-License-Identifier: MIT
"""The live figures (engine/support/stats.py): each read from a key the
server sends, each as shown, and served only from what it needs."""

import unittest
from dataclasses import fields
from unittest import mock

from engine.core.hardware import UNIT_SUFFIX
from engine.gpu.models import GpuReading
from engine.support import stats
from engine.support.models import Figures
from tests.engine.daemon_stub import client, make_daemon
from vendors.chassis.uniwill.driver import SENSORS

BATTERY = {"charge_full_mah": 6400, "voltage_design_mv": 15480, "voltage_mv": 15575}


def shown(tel: dict, *, dock: dict | None = None, stop: int = 100) -> dict:
    f = Figures(tel={**BATTERY, **tel}, dock=dock or {}, charge_stop=stop)
    return {s.id: (s.row(f)["label"], s.row(f)["text"]) for s in stats.STATS}


class EachFigure(unittest.TestCase):

    def test_every_key_read_is_one_the_server_sends(self):
        """A key misspelled shows '—' forever without an error."""
        seen = set()

        class Spy(dict):
            def get(self, k, default=None):
                seen.add(k)
                return super().get(k, default)

            def __getitem__(self, k):
                seen.add(k)
                return super().__getitem__(k)
        tel = Spy(status="Charging", current_ma=1, charge_now_mah=1, charge_full_mah=10,
                  voltage_mv=1, voltage_design_mv=1, capacity_pct=1)
        for s in stats.STATS:
            s.text(Figures(tel=tel))
        sent = set(client(make_daemon()).get("/api/telemetry").json())
        sent |= {f.name for f in fields(GpuReading)}
        sent |= {s.id + UNIT_SUFFIX.get(s.unit, "") for s in SENSORS}
        self.assertTrue(seen)
        self.assertLessEqual(seen, sent)

    def test_the_fans_duty_from_the_ecs_pwm(self):
        got = shown({"pwm1": 128, "pwm2": 255})
        self.assertEqual((got["fan_cpu"][1], got["fan_gpu"][1]), ("50 %", "100 %"))

    def test_the_gpu_asleep_says_so(self):
        self.assertEqual(shown({"gpu_state": "suspended"})["gpu_core"][1], "asleep")
        self.assertEqual(shown({"gpu_state": "active", "gpu_core_mhz": 2100})["gpu_core"][1],
                         "2100 MHz")

    def test_the_gpu_power_beside_the_cpus(self):
        got = shown({"gpu_state": "active", "gpu_power_w": 87.4, "package_w": 41.25})
        self.assertEqual(got["gpu_power"], ("Power", "87.4 W"))
        self.assertEqual(got["cpu_power"][1], "41.2 W")
        self.assertEqual(shown({"gpu_state": "suspended"})["gpu_power"][1], "asleep")
        self.assertEqual(stats.BY_ID["gpu_power"].needs, stats.GPU)

    def test_the_cooler_as_last_set_or_not_there(self):
        got = shown({}, dock={"present": True, "fan": 45, "pump": "medium"})
        self.assertEqual((got["dock_fan"][1], got["dock_pump"][1]), ("45 %", "Medium"))
        self.assertEqual(shown({}, dock={"present": False})["dock_pump"][1], "not connected")


class TheBattery(unittest.TestCase):

    def test_draining(self):
        got = shown({"status": "Discharging", "current_ma": 2100, "capacity_pct": 63,
                     "charge_now_mah": 4032, "power_source": "battery"})
        self.assertEqual(got["power_source"][1], "Battery")
        self.assertEqual(got["battery_rate"][1], "−32.51 Wh/h, −0.54 Wh/m")
        self.assertEqual(got["battery_pct"][1], "63 % (62.42 Wh/99.07 Wh)")
        self.assertEqual(got["battery_left"], ("To empty", "1:55"))

    def test_charging_to_where_the_charge_mode_stops(self):
        tel = {"status": "Charging", "current_ma": 2006, "charge_now_mah": 2304, "capacity_pct": 36}
        self.assertEqual(shown(tel, stop=80)["battery_left"], ("To full", "1:24"))
        self.assertEqual(shown(tel)["battery_left"], ("To full", "2:03"))
        self.assertEqual(shown(tel)["battery_rate"][1], "+31.05 Wh/h, +0.52 Wh/m")

    def test_past_the_stop_or_idle_no_time(self):
        past = {"status": "Charging", "current_ma": 500, "charge_now_mah": 5440}
        self.assertEqual(shown(past, stop=80)["battery_left"][1], "—")
        idle = shown({"status": "Full", "current_ma": 0, "charge_now_mah": 6400, "capacity_pct": 100})
        self.assertEqual((idle["battery_rate"][1], idle["battery_left"][1]), ("0.00 Wh/h, 0.00 Wh/m", "—"))


    def test_the_estimate_carries_the_charge_and_sets_the_rate(self):
        """Between the EC's steps: the charge carried forward, the rate the
        average of the steps, the time left from both."""
        tel = {"status": "Charging", "current_ma": 2006, "charge_now_mah": 3584,
               "capacity_pct": 56, "est_charge_mah": 3616, "est_rate_ma": 1600}
        got = shown(tel)
        self.assertEqual(got["battery_pct"][1], "56 % (55.98 Wh/99.07 Wh)")
        self.assertEqual(got["battery_rate"][1], "+24.77 Wh/h, +0.41 Wh/m")
        self.assertEqual(got["battery_left"], ("To full", "1:44"))


class Served(unittest.TestCase):

    def setUp(self):
        self.d = make_daemon()
        self.client = client(self.d)

    def test_the_catalogue_by_section(self):
        c = self.client.get("/api/stats/catalog").json()
        self.assertEqual(c["groups"], ["CPU", "GPU", "Fans", "Cooler", "Power"])
        self.assertEqual([s["id"] for s in c["stats"]], [s.id for s in stats.STATS])

    def test_only_those_named_in_their_order(self):
        rows = self.client.get("/api/stats?items=battery_pct,cpu_temp,nonsense").json()["rows"]
        self.assertEqual([r["id"] for r in rows], ["cpu_temp", "battery_pct"])

    def test_the_gpu_and_the_dock_asked_only_for_their_own(self):
        with mock.patch.object(self.d.gpu_telemetry, "get", return_value={}) as gpu, \
             mock.patch.object(self.d, "ask_dock", return_value={"present": False}) as dock:
            self.client.get("/api/stats?items=cpu_temp,battery_pct")
            self.assertEqual((gpu.call_count, dock.call_count), (0, 0))
            self.client.get("/api/stats?items=gpu_core,dock_pump")
            self.assertEqual((gpu.call_count, dock.call_count), (1, 1))

    def test_full_is_where_the_saved_charge_mode_stops(self):
        self.d.hw._charge_modes = lambda: [{"id": "balanced", "limit_pct": 80}]
        self.assertEqual(self.d.hw.charge_stop({"charge_profile": "balanced"}), 80)
        self.assertEqual(self.d.hw.charge_stop({"charge_threshold": 60}), 60)
        self.assertEqual(self.d.hw.charge_stop({}), 100)


if __name__ == "__main__":
    unittest.main()
