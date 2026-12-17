# SPDX-License-Identifier: MIT
"""The Statistics pane: figures above or below every page, each one read
from a key the server sends, kept per window; and the monitoring intervals
in Settings, which set how often the window asks."""

import re
import unittest
from dataclasses import fields

from hydroc.core.hardware import UNIT_SUFFIX
from hydroc.gpu.models import GpuReading
from tests.engine.daemon_stub import client, make_daemon
from tests.ui.test_native_ui import ui
from vendors.chassis.uniwill.driver import SENSORS


class StatsPane(unittest.TestCase):

    def setUp(self):
        self.src = ui()
        self.block = self.src[self.src.index("const STATS=["):self.src.index("const STAT_COLORS")]

    def test_every_figure_asked_for(self):
        ids = set(re.findall(r"\{id:'(\w+)'", self.block))
        self.assertEqual(ids, {
            "cpu_mhz", "cpu_temp", "cpu_load", "cpu_power",
            "gpu_core", "gpu_mem", "gpu_load", "gpu_temp",
            "fan_cpu", "fan_gpu", "dock_fan", "dock_pump",
            "power_source", "battery_rate", "battery_pct", "battery_left"})

    def test_each_key_read_is_one_the_server_sends(self):
        """A key misspelled here shows '—' forever without an error."""
        pane = self.src[self.src.index("const STATS=["):self.src.index("// The pane's frame")]
        read = set(re.findall(r"\bt\.(\w+)", pane))
        sent = set(client(make_daemon()).get("/api/telemetry").json())
        sent |= {f.name for f in fields(GpuReading)}
        sent |= {s.id + UNIT_SUFFIX.get(s.unit, "") for s in SENSORS}
        self.assertTrue(read, "no keys found: the pattern no longer matches")
        self.assertLessEqual(read, sent)

    def test_the_cooler_is_what_was_last_set_and_said_so(self):
        self.assertIn("l.present?f(l):'not connected'", self.src)
        self.assertIn("what the service last set", self.block)
        self.assertIn("if(statsWantDock())pollDock()", self.src)

    def test_kept_per_window_on_top_or_below(self):
        self.assertIn("localStorage.setItem(STATS_KEY", self.src)
        self.assertIn(".stats.bottom{order:3;", self.src)
        self.assertIn('id="stats" hidden', self.src)

    def test_the_gpu_is_asked_for_while_the_pane_shows_its_clocks(self):
        self.assertIn("const wantGpu=()=>statsWantGpu()||", self.src)

    def test_to_empty_while_draining_to_full_while_charging(self):
        i = self.src.index("function batteryLeft")
        body = self.src[i:self.src.index("function hoursMinutes")]
        self.assertIn("if(t.status==='Discharging')return hoursMinutes(now/ma)", body)
        self.assertIn("t.charge_full_mah*chargeStop()/100-now", body)
        self.assertIn("head:t=>t.status==='Charging'?'To full':'To empty'", self.block)

    def test_charging_stops_where_the_charge_mode_does(self):
        self.assertIn("S.state.charge_threshold||chargeLimit(S.state.charge_profile)||100", self.src)

    def test_the_battery_in_percent_and_wh(self):
        self.assertIn("`${t.capacity_pct} % (${wh(t.charge_now_mah)} Wh/${wh(t.charge_full_mah)} Wh)`",
                      self.src)

    def test_each_section_a_box_in_a_colour_kept_per_window(self):
        block = self.src[self.src.index("const STAT_COLORS=["):self.src.index("const STAT_COLOR_BY_ID")]
        self.assertEqual(re.findall(r"\{id:'(\w+)'", block)[0], "plain")
        self.assertTrue(all(re.fullmatch(r"#[0-9a-f]{6}", h) for h in re.findall(r"hex:'([^']+)'", block)))
        self.assertIn("STAT_GROUPS.includes(g)&&STAT_COLOR_BY_ID[c]", self.src)
        self.assertIn('<div class="sgrp tinted" style="--tint:${c.hex}">', self.src)


class MonitoringIntervals(unittest.TestCase):

    def setUp(self):
        self.src = ui()

    def test_settings_sets_each_source(self):
        self.assertIn("postJSON('/api/monitoring',{[i.dataset.monitor]:Number(i.value)})", self.src)
        self.assertEqual(set(re.findall(r"\{id:'(\w+)',name:'", self.src[
            self.src.index("const MONITOR_SOURCES"):self.src.index("function monitoringCard")])),
            {"ec", "kernel"})

    def test_the_window_asks_at_the_faster_interval(self):
        self.assertIn("Math.min(m.ec.ms,m.kernel.ms)", self.src)
        self.assertIn("setTimeout(pollLoop,pollMs())", self.src)
        self.assertNotIn("setInterval(poll,", self.src)

    def test_the_graphs_say_what_they_span(self):
        self.assertIn("${graphSpan()}", self.src)


if __name__ == "__main__":
    unittest.main()
