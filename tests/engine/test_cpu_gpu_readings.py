# SPDX-License-Identifier: MIT
"""The Overview's live figures: the CPU's load and clock, and the GPU's
power, clocks and load, read only while it's awake."""

import os
import shutil
import subprocess
import tempfile
import unittest

from engine.gpu import device
from engine.gpu.readings import GpuReadings
from engine.performance.cpuload import CpuLoad
from engine.support.sampled import Sampled
from tests.engine.daemon_stub import client, make_daemon


def put(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(text)


class Cpu(unittest.TestCase):

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        self.stat = os.path.join(self.d, "stat")
        self.cpu = CpuLoad(stat=self.stat, cpufreq=os.path.join(self.d, "cpu[0-9]*/cpufreq"))

    def test_load_is_the_share_not_idle_between_two_readings(self):
        #             user nice system idle iowait irq softirq
        put(self.stat, "cpu  100 0 100 700 100 0 0\ncpu0 1 2 3\n")
        self.assertIsNone(self.cpu.read().cpu_load_pct)        # nothing before
        put(self.stat, "cpu  250 0 150 1000 200 0 0\n")
        self.assertEqual(self.cpu.read().cpu_load_pct, 33.3)   # 200 busy of 600

    def test_clock_averages_the_cores_preferring_what_they_delivered(self):
        put(os.path.join(self.d, "cpu0/cpufreq/cpuinfo_avg_freq"), "4000000")
        put(os.path.join(self.d, "cpu0/cpufreq/scaling_cur_freq"), "1000000")
        put(os.path.join(self.d, "cpu1/cpufreq/scaling_cur_freq"), "2000000")
        self.assertEqual(self.cpu.read().cpu_mhz, 3000)

    def test_nothing_to_read(self):
        r = self.cpu.read()
        self.assertEqual((r.cpu_load_pct, r.cpu_mhz), (None, None))


class Gpu(unittest.TestCase):

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        self.calls = []

    def reader(self, state: str, out: str = "10.25, 180, 405, 7", code: int = 0):
        put(os.path.join(self.d, "power/runtime_status"), state)

        def run(cmd, **kw):
            self.calls.append(cmd)
            return subprocess.CompletedProcess(cmd, code, out, "")
        return GpuReadings(self.d, run=run, which=lambda n: "/usr/bin/" + n)

    def test_awake_it_reads_power_clocks_and_load(self):
        r = self.reader("active").read()
        self.assertEqual((r.gpu_state, r.gpu_power_w, r.gpu_core_mhz, r.gpu_mem_mhz, r.gpu_load_pct),
                         ("active", 10.2, 180, 405, 7))

    def test_asleep_the_driver_is_never_asked(self):
        r = self.reader("suspended").read()
        self.assertEqual((r.gpu_state, r.gpu_power_w), ("suspended", None))
        self.assertEqual(self.calls, [])

    def test_a_figure_the_driver_doesnt_have(self):
        r = self.reader("active", out="[N/A], 180, 405, 7").read()
        self.assertEqual((r.gpu_power_w, r.gpu_core_mhz), (None, 180))

    def test_the_driver_failing(self):
        r = self.reader("active", code=9).read()
        self.assertEqual((r.gpu_state, r.gpu_load_pct), ("active", None))

    def test_no_gpu(self):
        r = GpuReadings(None, run=lambda *a, **k: self.fail("asked")).read()
        self.assertIsNone(r.gpu_state)

    def test_runtime_pm_is_read_without_waking_it(self):
        put(os.path.join(self.d, "power/runtime_status"), "suspended")
        self.assertEqual(device.rtx_state(self.d), "suspended")
        self.assertIsNone(device.rtx_state(None))


if __name__ == "__main__":
    unittest.main()


class Route(unittest.TestCase):
    """/api/telemetry reads the GPU only when a page asks for it."""

    def setUp(self):
        self.asked = []
        d = make_daemon()
        d.gpu_telemetry = Sampled(lambda: self.asked.append(1) or {"gpu_state": "active",
                                                                   "gpu_load_pct": 5})
        d.kernel_telemetry = Sampled(lambda: {"cpu_load_pct": 3.0})
        self.client = client(d, token=False)

    def get(self, path: str) -> dict:
        r = self.client.get(path)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_without_asking_the_gpu_is_left_alone(self):
        t = self.get("/api/telemetry")
        self.assertEqual((t["cpu_load_pct"], "gpu_state" in t, self.asked), (3.0, False, []))

    def test_asked_for(self):
        t = self.get("/api/telemetry?gpu=1")
        self.assertEqual((t["gpu_load_pct"], self.asked), (5, [1]))
