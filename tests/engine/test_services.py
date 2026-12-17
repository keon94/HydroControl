# SPDX-License-Identifier: MIT
"""The process's services: started in order, stopped in reverse, and one
that fails to start doesn't stop the others."""

import unittest
from unittest import mock

from hydroc.core.services import Service, Services, Simple


class Recorder(Service):
    def __init__(self, name, log, fail=False):
        self.name, self.log, self.fail = name, log, fail

    def start(self):
        if self.fail:
            raise RuntimeError("no hardware")
        self.log.append(("start", self.name))

    def stop(self):
        self.log.append(("stop", self.name))

    def status(self):
        return {"busy": True}


class ServicesTest(unittest.TestCase):

    def setUp(self):
        p = mock.patch("hydroc.core.services.log")
        p.start()
        self.addCleanup(p.stop)

    def test_started_in_order_stopped_in_reverse(self):
        log = []
        s = Services()
        s.add(Recorder("a", log), Recorder("b", log))
        s.start()
        s.stop()
        self.assertEqual(log, [("start", "a"), ("start", "b"),
                               ("stop", "b"), ("stop", "a")])

    def test_one_failing_leaves_the_others_running(self):
        log = []
        s = Services()
        s.add(Recorder("a", log, fail=True), Recorder("b", log))
        s.start()
        st = s.status()
        self.assertFalse(st["a"]["running"])
        self.assertEqual(st["a"]["error"], "no hardware")
        self.assertTrue(st["b"]["running"])
        self.assertTrue(st["b"]["busy"])
        s.stop()
        self.assertNotIn(("stop", "a"), log)     # never started, never stopped

    def test_some_first_then_the_rest(self):
        """The server starts the tokens at once and the rest when the gate opens."""
        log = []
        s = Services()
        s.add(Recorder("a", log), Recorder("tokens", log), Recorder("b", log))
        s.start(names={"tokens"})
        self.assertEqual(log, [("start", "tokens")])
        s.start()
        s.start()
        self.assertEqual(log, [("start", "tokens"), ("start", "a"), ("start", "b")])

    def test_names_are_unique(self):
        s = Services()
        s.add(Simple("a", lambda: None))
        with self.assertRaises(ValueError):
            s.add(Simple("a", lambda: None))

    def test_simple_calls_what_it_was_given(self):
        calls = []
        svc = Simple("x", lambda: calls.append("start"), lambda: calls.append("stop"),
                     lambda: {"n": 1})
        s = Services()
        s.add(svc)
        s.start()
        self.assertEqual(s.status()["x"]["n"], 1)
        s.stop()
        self.assertEqual(calls, ["start", "stop"])
        self.assertIs(s.get("x"), svc)

    def test_the_server_names_its_services(self):
        from tests.engine.daemon_stub import make_daemon
        d = make_daemon()
        d.add_services()
        names = list(d.services.status())
        self.assertEqual(names[-1], "events")       # subscribers first, the hub last
        self.assertIn("tokens", names)


if __name__ == "__main__":
    unittest.main()
