# SPDX-License-Identifier: MIT
"""/api/events: the one stream every client reads -- what changed, the
readings once a sample at the interval picked in Settings, and the figures
it asked for -- with the machine read only while someone listens."""

import json
import queue
import threading
import time
import unittest
import urllib.request
from unittest import mock

from hydroc.security import apitoken
from hydroc.server import feed
from hydroc.server.broadcast import Broadcaster
from hydroc.server.models.events import TOPICS
from hydroc.server.models.system import Telemetry
from hydroc.server.schema import build_schema
from tests.engine.daemon_stub import make_daemon, serve, start


class Stream:
    """An open /api/events, its events read on a thread into a queue."""

    def __init__(self, port: int, query: str = "") -> None:
        self.resp = urllib.request.urlopen(
            f"http://127.0.0.1:{port}/api/events{query}", timeout=10)
        self.events: queue.Queue = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        try:
            for raw in self.resp:
                line = raw.decode().strip()
                if line.startswith("data:"):
                    self.events.put((time.monotonic(), json.loads(line[5:])))
        except (OSError, ValueError, AttributeError):    # closed under it
            pass

    def next(self, kind: str, timeout: float = 5.0) -> tuple[float, dict]:
        """The next event of `kind`, and when it came."""
        end = time.monotonic() + timeout
        while True:
            at, event = self.events.get(timeout=max(0.01, end - time.monotonic()))
            if event["kind"] == kind:
                return at, event

    def kinds(self, wait: float) -> set[str]:
        """The kinds that came within `wait` seconds."""
        time.sleep(wait)
        out = set()
        while not self.events.empty():
            out.add(self.events.get()[1]["kind"])
        return out

    def close(self) -> None:
        self.resp.close()


class EventStreamTest(unittest.TestCase):

    def setUp(self):
        self.d = make_daemon()
        self.port = serve(self, self.d)

    def open(self, query: str = "") -> Stream:
        s = Stream(self.port, query)
        self.addCleanup(s.close)
        return s

    def post(self, path: str, body: dict) -> int:
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", apitoken.HEADER: self.d.tokens.token})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code

    def test_first_everything_changed_then_the_readings(self):
        s = self.open()
        self.assertEqual(s.resp.headers["Content-Type"].split(";")[0], "text/event-stream")
        _, first = s.events.get(timeout=5)
        self.assertEqual(first, {"kind": "changed", "topics": list(TOPICS), "cause": "connected"})
        _, tel = s.next("telemetry")
        self.assertIn("preset_seq", tel["telemetry"])

    def test_the_figures_only_when_asked(self):
        self.assertNotIn("stats", self.open().kinds(1.5))
        s = self.open("?stats=&telemetry=false")
        kinds = s.kinds(1.5)
        self.assertIn("stats", kinds)
        self.assertNotIn("telemetry", kinds)

    def test_the_readings_come_at_the_interval_picked_in_settings(self):
        self.assertEqual(self.post("/api/monitoring", {"ec": 500, "kernel": 500}), 200)
        s = self.open()
        s.next("telemetry")
        a, _ = s.next("telemetry")
        b, _ = s.next("telemetry")
        self.assertLess(b - a, 0.85)

    def test_a_change_that_went_through_is_told(self):
        s = self.open()
        s.next("telemetry")
        self.assertEqual(self.post("/api/monitoring", {"ec": 1000}), 200)
        _, ev = s.next("changed")
        self.assertEqual(ev["topics"], ["system"])
        self.assertEqual(ev["cause"], "POST /api/monitoring")

    def test_a_refused_change_is_not(self):
        s = self.open()
        s.next("telemetry")
        self.assertEqual(self.post("/api/monitoring", {"ec": 1}), 400)
        self.assertNotIn("changed", s.kinds(1.2))

    def test_the_machine_is_read_only_while_someone_listens(self):
        self.assertEqual(self.d.broadcast.listening, 0)
        s = self.open()
        s.next("telemetry")
        self.assertEqual(self.d.broadcast.listening, 1)
        with mock.patch.object(self.d, "readings", wraps=self.d.readings) as reads:
            s.close()
            time.sleep(2.5)
        self.assertEqual(self.d.broadcast.listening, 0)
        self.assertLessEqual(reads.call_count, 1)        # the turn under way, at most


class StopTest(unittest.TestCase):

    def test_an_open_stream_never_holds_up_a_stop(self):
        """systemctl stop with a window open: its stream ends with the
        server rather than holding the stop for the grace period."""
        d = make_daemon()
        port, stop = start(d)
        s = Stream(port)
        self.addCleanup(s.close)
        s.next("telemetry")
        with self.assertNoLogs("uvicorn", "ERROR"):
            began = time.monotonic()
            stop()
        self.assertLess(time.monotonic() - began, 0.5)


class SettingsCheckTest(unittest.TestCase):

    def test_what_the_hardware_holds_changing_is_told(self):
        d = make_daemon()
        d.broadcast = Broadcaster(d, check_every_s=0.2)
        prints = iter(["a", "a", "b"] + ["b"] * 100)
        with mock.patch.object(feed, "settings_print", lambda _d: next(prints)):
            s = Stream(serve(self, d))
            self.addCleanup(s.close)
            _, ev = s.next("changed")              # connected
            _, ev = s.next("changed")
        self.assertEqual(ev, {"kind": "changed", "topics": ["system"], "cause": "read"})


class MarksTest(unittest.TestCase):

    def tel(self, **kw) -> Telemetry:
        return Telemetry(**{"preset_seq": 1, "fan_seq": 1, "cooling": "air",
                            "power_source": "ac", "held": False, **kw})

    def test_nothing_before_the_first_reading(self):
        self.assertEqual(feed.changed_marks(None, self.tel()), [])

    def test_each_mark_names_its_parts(self):
        was = feed.marks(self.tel())
        self.assertEqual(feed.changed_marks(was, self.tel()), [])
        self.assertEqual(feed.changed_marks(was, self.tel(fan_seq=2)), ["fans"])
        self.assertEqual(feed.changed_marks(was, self.tel(preset_seq=2)),
                         ["performance", "system"])
        self.assertEqual(feed.changed_marks(was, self.tel(power_source="battery")),
                         ["battery", "performance", "system"])


class SchemaTest(unittest.TestCase):

    def test_the_events_are_typed_in_the_schema(self):
        op = build_schema()["paths"]["/api/events"]["get"]
        content = op["responses"]["200"]["content"]["text/event-stream"]
        self.assertNotIn("itemSchema", content)
        kinds = content["schema"]["discriminator"]["mapping"]
        self.assertEqual(set(kinds), {"telemetry", "stats", "changed"})
        self.assertNotIn("security", op)


if __name__ == "__main__":
    unittest.main()
