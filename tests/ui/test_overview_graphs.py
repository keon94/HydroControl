# SPDX-License-Identifier: MIT
"""The Overview's graphs: each figure asked for, toggled per browser, in one
or two columns, and the GPU's asked for only while one of its graphs is on."""

import re
import unittest

from tests.ui.test_native_ui import ui

FIGURES = {"package_w", "cpu_mhz", "cpu_load_pct", "cpu_temp_c",
           "gpu_power_w", "gpu_core_mhz", "gpu_mem_mhz", "gpu_load_pct"}


class OverviewGraphs(unittest.TestCase):

    def setUp(self):
        self.src = ui()

    def test_every_figure_asked_for_has_a_graph(self):
        block = self.src[self.src.index("const GRAPHS=["):self.src.index("const GRAPH_BY_ID")]
        self.assertEqual(set(re.findall(r"key:'(\w+)'", block)), FIGURES)

    def test_the_choice_is_kept(self):
        self.assertIn("localStorage.setItem(GRAPHS_KEY", self.src)

    def test_one_column_or_two_by_the_room(self):
        self.assertIn("container-type:inline-size", self.src)
        self.assertIn("@container (min-width:760px){.graphs{grid-template-columns:1fr 1fr}}", self.src)

    def test_the_gpu_is_asked_for_only_while_a_graph_of_it_shows(self):
        self.assertIn("api('/api/telemetry'+(wantGpu()?'?gpu=1':''))", self.src)
        self.assertIn("S.section==='overview'&&S.graphs.some(id=>GRAPH_BY_ID[id].gpu)", self.src)


if __name__ == "__main__":
    unittest.main()
