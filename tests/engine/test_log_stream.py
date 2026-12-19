# SPDX-License-Identifier: MIT
"""The server's log as the app's log pane sees it: the lines kept in
memory, then each new one, streamed as Server-Sent Events."""

import json
import logging
import queue
import threading
import time
import unittest
import urllib.error
import urllib.request

from unittest import mock

from engine.security import apitoken
from engine.server.routes import logstream
from engine.support import logs
from tests.engine.daemon_stub import make_daemon, serve, start


def record(msg, level=logging.INFO, name="openchassis.test"):
    return logging.LogRecord(name, level, __file__, 1, msg, None, None)


class RecentTest(unittest.TestCase):

    def test_lines_are_numbered_and_the_oldest_drop_off(self):
        r = logs.Recent(capacity=3)
        for i in range(5):
            r.handle(record(f"line {i}"))
        self.assertEqual([(x.seq, x.msg) for x in r.lines],
                         [(3, "line 2"), (4, "line 3"), (5, "line 4")])

    def test_a_listener_gets_what_was_kept_after_its_seq_then_each_new_line(self):
        r = logs.Recent()
        for i in range(3):
            r.handle(record(f"old {i}"))
        kept, q = r.subscribe(after=1)
        self.assertEqual([x.msg for x in kept], ["old 1", "old 2"])
        r.handle(record("new", logging.WARNING, "openchassis.dock"))
        line = q.get_nowait()
        self.assertEqual((line.seq, line.level, line.name, line.msg),
                         (4, "WARNING", "openchassis.dock", "new"))

    def test_a_listener_that_stops_reading_never_holds_up_the_log(self):
        r = logs.Recent()
        _, q = r.subscribe(backlog=2)
        for i in range(5):
            r.handle(record(f"l{i}"))                 # no exception, no wait
        self.assertEqual(q.qsize(), 2)
        self.assertEqual(len(r.lines), 5)

    def test_one_that_left_gets_nothing_more(self):
        r = logs.Recent()
        _, q = r.subscribe()
        r.unsubscribe(q)
        r.handle(record("after"))
        with self.assertRaises(queue.Empty):
            q.get_nowait()

    def test_a_traceback_is_part_of_its_line(self):
        r = logs.Recent()
        try:
            raise ValueError("boom")
        except ValueError:
            import sys
            rec = logging.LogRecord("openchassis.x", logging.ERROR, __file__, 1, "failed",
                                    None, sys.exc_info())
        r.handle(rec)
        self.assertIn("ValueError: boom", r.lines[-1].msg)

    def test_setup_keeps_the_openchassis_lines(self):
        import io
        logs.setup(stream=io.StringIO())
        logging.getLogger("openchassis.test").info("kept for the pane")
        self.assertEqual(logs.recent.lines[-1].msg, "kept for the pane")


class StreamTest(unittest.TestCase):

    def setUp(self):
        self.recent = logs.Recent()
        self._was, logs.recent = logs.recent, self.recent
        self.addCleanup(setattr, logs, "recent", self._was)
        self.d = make_daemon()
        self.port = serve(self, self.d)

    def open(self, query="", headers=None, token=True):
        headers = dict(headers or {})
        if token:
            headers[apitoken.HEADER] = self.d.tokens.token
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/logs/stream{query}",
                                     headers=headers)
        resp = urllib.request.urlopen(req, timeout=5)
        self.addCleanup(resp.close)
        return resp

    @staticmethod
    def events(resp, n):
        """The first `n` events, keepalive comments aside."""
        buf, blocks = b"", []
        while len(blocks) < n:
            buf += resp.read1(4096)
            blocks = [b for b in buf.decode().split("\n\n")[:-1]
                      if not b.startswith(":")]
        out = []
        for block in blocks[:n]:
            fields = dict(line.split(": ", 1) for line in block.splitlines())
            run, _, seq = fields["id"].rpartition("-")
            assert run == logs.RUN
            out.append((int(seq), json.loads(fields["data"])))
        return out

    def test_kept_lines_then_live_ones(self):
        for i in range(3):
            self.recent.handle(record(f"before {i}"))
        resp = self.open(f"?after={logs.RUN}-1")
        self.assertTrue(resp.headers["Content-Type"].startswith("text/event-stream"))

        def later():
            time.sleep(0.2)
            self.recent.handle(record("live"))
        threading.Thread(target=later).start()
        got = self.events(resp, 3)
        self.assertEqual([(i, d["msg"]) for i, d in got],
                         [(2, "before 1"), (3, "before 2"), (4, "live")])
        self.assertEqual(set(got[0][1]), {"seq", "t", "level", "name", "msg", "run"})

    def test_a_reconnect_resumes_after_the_last_event_it_had(self):
        for i in range(4):
            self.recent.handle(record(f"l{i}"))
        resp = self.open("", {"Last-Event-ID": f"{logs.RUN}-3"})
        self.assertEqual([d["msg"] for _, d in self.events(resp, 1)], ["l3"])

    def test_another_run_s_id_or_a_bad_one_is_from_the_start(self):
        self.recent.handle(record("first"))
        self.recent.handle(record("second"))
        for asked in ("?after=1234.5-1", "?after=nope", f"?after={logs.RUN}-x"):
            with self.subTest(asked):
                resp = self.open(asked)
                self.assertEqual(self.events(resp, 1)[0][1]["msg"], "first")


    def test_an_idle_stream_is_kept_open_with_comments(self):
        with mock.patch.object(logstream, "LOG_KEEPALIVE_S", 0.3):
            resp = self.open()
        buf = b""
        while b": keepalive" not in buf:
            buf += resp.read1(4096)

    def test_an_open_stream_never_holds_up_a_stop(self):
        """systemctl stop with the log pane open: the stream waits for its
        next line on the loop, so it ends with the server, rather than
        holding the stop for up to a keepalive."""
        d = make_daemon()
        port, stop = start(d)
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/logs/stream",
                                     headers={apitoken.HEADER: d.tokens.token})
        resp = urllib.request.urlopen(req, timeout=5)
        self.addCleanup(resp.close)
        began = time.monotonic()
        stop()
        self.assertLess(time.monotonic() - began, logstream.LOG_KEEPALIVE_S / 3)

    def test_refused_without_the_token(self):
        for headers in ({}, {apitoken.HEADER: "00" * 32}):
            with self.subTest(headers), \
                    self.assertRaises(urllib.error.HTTPError) as caught:
                self.open(headers=headers, token=False)
            self.assertEqual(caught.exception.code, 403)

    def test_refused_through_another_host_name(self):
        # DNS rebinding: a page's own name, resolving to 127.0.0.1.
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.open(headers={"Host": "evil.example:8781"})
        self.assertEqual(caught.exception.code, 403)


if __name__ == "__main__":
    unittest.main()
