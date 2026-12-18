# SPDX-License-Identifier: MIT
"""How often the machine's figures are read: the EC's and the kernel's,
each at its own interval, picked in Settings within config/app.yaml's
bounds, kept in the profile, the same for every window."""

import os
import tempfile
import unittest

from hydroc.core import appconfig
from hydroc.support import monitoring
from hydroc.support.models import MonitorBounds
from hydroc.support.sampled import Sampled
from tests.engine.daemon_stub import client, make_daemon

EC_KEY, KERNEL_KEY = monitoring.KEYS[monitoring.EC], monitoring.KEYS[monitoring.KERNEL]


class Bounds(unittest.TestCase):

    def tearDown(self):
        appconfig.load.cache_clear()

    def test_the_apps_own(self):
        got = monitoring.bounds()
        self.assertEqual(got[monitoring.EC], MonitorBounds(500, 10000, 1000))
        self.assertEqual(got[monitoring.KERNEL], MonitorBounds(250, 10000, 1000))

    def test_a_default_out_of_its_bounds_falls_back(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "app.yaml")
            with open(path, "w") as fh:
                fh.write("cpu: {supported_tools: []}\ngpu: {supported_tools: []}\n"
                         "monitoring:\n"
                         "  ec: {min_ms: 500, max_ms: 1000, default_ms: 5000}\n"
                         "  kernel: {min_ms: 250, max_ms: 1000, default_ms: 500}\n")
            with self.assertLogs(monitoring.log, "ERROR"):
                self.assertEqual(monitoring.bounds(path), monitoring.FALLBACK)

    def test_a_file_that_isnt_valid_falls_back(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "app.yaml")
            with open(path, "w") as fh:
                fh.write("cpu: [\n")
            with self.assertLogs(monitoring.log, "ERROR"):
                self.assertEqual(monitoring.bounds(path), monitoring.FALLBACK)


class Picked(unittest.TestCase):
    """The daemon's monitoring service, its route, and its samplers."""

    def setUp(self):
        self.d = make_daemon()
        self.client = client(self.d)

    def ages(self):
        return {"ec": self.d.ec_telemetry._max_age,
                "kernel": (self.d.kernel_telemetry._max_age, self.d.gpu_telemetry._max_age)}

    def test_none_picked_is_each_default(self):
        self.d.monitoring.start()
        got = self.client.get("/api/state").json()["monitoring"]
        self.assertEqual(got["ec"], {"ms": 1000, "min_ms": 500, "max_ms": 10000, "default_ms": 1000})
        self.assertEqual(got["kernel"]["ms"], 1000)
        self.assertEqual(self.ages(), {"ec": 0.9, "kernel": (0.9, 0.9)})

    def test_picked_is_saved_and_in_force_at_once(self):
        r = self.client.post("/api/monitoring", json={"ec": 2000, "kernel": 250})
        self.assertEqual(r.status_code, 200, r.json())
        self.assertEqual(r.json()["monitoring"]["ec"]["ms"], 2000)
        self.assertEqual((self.d.profiles.profile[EC_KEY], self.d.profiles.profile[KERNEL_KEY]),
                         (2000, 250))
        self.assertEqual(self.ages(), {"ec": 1.8, "kernel": (0.225, 0.225)})

    def test_one_source_alone_leaves_the_other(self):
        self.client.post("/api/monitoring", json={"kernel": 500})
        self.client.post("/api/monitoring", json={"ec": 3000})
        got = self.client.get("/api/state").json()["monitoring"]
        self.assertEqual((got["ec"]["ms"], got["kernel"]["ms"]), (3000, 500))

    def test_out_of_bounds_or_not_a_number_is_refused_and_nothing_saved(self):
        for body in ({"ec": 100}, {"kernel": 20000}, {"ec": "fast"}, {"ec": 1000.5},
                     {"ec": True}, {}, {"gpu": 500}):
            r = self.client.post("/api/monitoring", json=body)
            self.assertEqual(r.status_code, 400, body)
        self.assertNotIn(EC_KEY, self.d.profiles.profile)

    def test_a_saved_one_out_of_bounds_is_the_default(self):
        self.d.profiles.profile[EC_KEY] = 50          # the bounds moved since
        self.d.monitoring.start()
        self.assertEqual(self.d.monitoring.intervals(self.d.profiles.profile)["ec"], 1000)

    def test_it_needs_the_token(self):
        bare = client(self.d, token=False)
        self.assertEqual(bare.post("/api/monitoring", json={"ec": 2000}).status_code, 403)


class Sources(unittest.TestCase):
    """A window asking often gets the EC read only once an EC interval."""

    def test_each_source_read_at_its_own_interval(self):
        now = [0.0]
        reads = {"ec": 0, "kernel": 0}

        def read(src):
            reads[src] += 1
            return {src: reads[src]}

        ec = Sampled(lambda: read("ec"), clock=lambda: now[0])
        kernel = Sampled(lambda: read("kernel"), clock=lambda: now[0])
        d = make_daemon()
        d.ec_telemetry, d.kernel_telemetry = ec, kernel
        svc = monitoring.MonitoringService(load=d.load, update=d.update,
                                           samplers={"ec": [ec], "kernel": [kernel]})
        svc.set({"ec": 2000, "kernel": 250})
        c = client(d)
        for _ in range(8):                             # 2 s, asked every 250 ms
            c.get("/api/telemetry")
            now[0] += 0.25
        self.assertEqual(reads, {"ec": 1, "kernel": 8})


if __name__ == "__main__":
    unittest.main()
