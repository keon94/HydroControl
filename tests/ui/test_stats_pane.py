# SPDX-License-Identifier: MIT
"""The Statistics pane: figures above or below every page, each one read
from a key the server sends, kept per window; and the monitoring intervals
in Settings, which set how often the window asks."""

import re
import unittest

from tests.ui.test_native_ui import ui


class StatsPane(unittest.TestCase):
    """The figures are the server's (tests/engine/test_stats.py): the pane
    lists its catalogue and shows the rows it serves."""

    def setUp(self):
        self.src = ui()

    def test_the_figures_come_from_the_server(self):
        self.assertIn("api('/api/stats/catalog')", self.src)
        self.assertIn("q.set('stats',shown.map(s=>s.id).join(','))", self.src)
        self.assertIn("ev.kind==='stats'", self.src)
        self.assertNotIn("const STATS=[", self.src)

    def test_the_label_follows_the_server(self):
        self.assertIn("b.textContent=r.text;b.previousElementSibling.textContent=r.label;", self.src)

    def test_kept_per_window_on_top_or_below(self):
        self.assertIn("localStorage.setItem(STATS_KEY", self.src)
        self.assertIn(".stats.bottom{order:3;", self.src)
        self.assertIn('id="stats" hidden', self.src)

    def test_the_overviews_gpu_ask_is_the_graphs_alone(self):
        self.assertIn("const wantGpu=()=>S.section==='overview'&&", self.src)

    def test_each_section_a_box_in_a_colour_kept_per_window(self):
        block = self.src[self.src.index("const STAT_COLORS=["):self.src.index("const STAT_COLOR_BY_ID")]
        self.assertEqual(re.findall(r"\{id:'(\w+)'", block)[0], "plain")
        self.assertTrue(all(re.fullmatch(r"#[0-9a-f]{6}", h) for h in re.findall(r"hex:'([^']+)'", block)))
        self.assertIn('<div class="sgrp tinted" style="--tint:${c.hex}">', self.src)


class MonitoringIntervals(unittest.TestCase):

    def setUp(self):
        self.src = ui()

    def test_settings_sets_each_source(self):
        self.assertIn("postJSON('/api/monitoring',{[i.dataset.monitor]:Number(i.value)})", self.src)
        self.assertEqual(set(re.findall(r"\{id:'(\w+)',name:'", self.src[
            self.src.index("const MONITOR_SOURCES"):self.src.index("function monitoringCard")])),
            {"ec", "kernel"})

    def test_the_window_is_told_at_the_interval_the_daemon_samples(self):
        """The readings come on the daemon's stream; the page asks on no timer."""
        self.assertIn("Math.min(m.ec.ms,m.kernel.ms)", self.src)   # what the graphs span
        self.assertIn("new EventSource('/api/events'", self.src)
        self.assertNotIn("api('/api/telemetry'", self.src)
        self.assertNotIn("setInterval(refreshState", self.src)

    def test_the_graphs_say_what_they_span(self):
        self.assertIn("${graphSpan()}", self.src)



class ChargeEstimationSamples(unittest.TestCase):

    def test_the_battery_page_sets_the_number_from_the_service(self):
        src = ui()
        self.assertIn("${statsCard()}${monitoringCard()}`", src)
        battery = src[src.index("function vBatt()"):src.index("function vLight()")]
        self.assertIn("${chargeEstimateCard()}", battery)
        self.assertIn("bindChargeEstimate();", src)
        self.assertIn("Charge Estimation Samples", src)
        self.assertIn("postJSON('/api/charge-estimate',{samples:Number(cs.value)})", src)
        self.assertIn("if(d.charge_estimate)S.chargeEstimate=d.charge_estimate;", src)

if __name__ == "__main__":
    unittest.main()
