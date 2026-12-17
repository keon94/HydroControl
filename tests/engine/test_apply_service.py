# SPDX-License-Identifier: MIT
"""The apply service: the saved settings back at boot, once per boot
however often the server restarts, and after every resume."""

import os
import tempfile
import unittest
from unittest import mock

from hydroc import apply
from hydroc.core.models import Applied, Change


class Hub:
    def __init__(self):
        self.started, self.woke = [], []

    def on_start(self, fn):
        self.started.append(fn)

    def on_resume(self, fn):
        self.woke.append(fn)


class ApplyServiceTest(unittest.TestCase):

    def setUp(self):
        self.mark = os.path.join(tempfile.mkdtemp(), "run", "applied")
        self.calls = []
        self.hub = Hub()
        p = mock.patch.object(apply, "log")
        p.start()
        self.addCleanup(p.stop)
        self.up = mock.patch.object(apply, "uptime_s", return_value=40.0)
        self.up.start()
        self.addCleanup(self.up.stop)

    def service(self, result=None, fail=None):
        def fn(reason):
            self.calls.append(reason)
            if fail:
                raise fail
            return result or Applied(reason, "test", [Change("charge_limit", 100, 80)])
        s = apply.ApplyService(self.hub, fn, mark=self.mark)
        s.start()
        return s

    def test_boot_applies_and_marks_it_done(self):
        s = self.service()
        self.hub.started[0]()
        self.assertEqual(self.calls, ["boot"])
        self.assertTrue(os.path.exists(self.mark))
        self.assertEqual(s.status()["last"]["changes"], ["charge_limit: 100 -> 80"])

    def test_a_restart_the_same_boot_does_not_apply_again(self):
        self.service()
        self.hub.started[0]()
        again = apply.ApplyService(Hub(), lambda r: self.calls.append(r), mark=self.mark)
        again.at_start()
        self.assertEqual(self.calls, ["boot"])

    def test_a_first_start_long_after_boot_is_not_called_boot(self):
        """found.py's "boot" record is what survived a power cycle."""
        self.up.stop()
        for up in (3600.0, None):
            self.calls.clear()
            os.path.exists(self.mark) and os.remove(self.mark)
            with mock.patch.object(apply, "uptime_s", return_value=up):
                self.service()
                self.hub.started[-1]()
            self.assertEqual(self.calls, ["start"])
        self.up.start()

    def test_every_resume_applies(self):
        self.service()
        self.hub.woke[0]()
        self.hub.woke[0]()
        self.assertEqual(self.calls, ["resume", "resume"])
        self.assertFalse(os.path.exists(self.mark))

    def test_a_failure_is_reported_not_raised(self):
        s = self.service(fail=SystemExit("/etc/hydroc/profile.json: bad JSON"))
        self.hub.started[0]()
        self.assertFalse(s.status()["last"]["ok"])
        self.assertIn("bad JSON", s.status()["last"]["error"])
        self.assertTrue(os.path.exists(self.mark))   # boot happened; not retried


class ServerOrderTest(unittest.TestCase):

    def test_apply_starts_before_what_acts_on_the_hardware(self):
        from hydroc import server
        from hydroc.core.services import Services
        s = Services()
        server.add_services(s)
        names = list(s.status())
        self.assertLess(names.index("apply"), names.index("presets"))
        self.assertLess(names.index("apply"), names.index("power"))


if __name__ == "__main__":
    unittest.main()
