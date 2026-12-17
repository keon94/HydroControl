# SPDX-License-Identifier: MIT
"""The daemon says what it is doing, and why when it can't.

This exists because a second copy of the daemon, started by hand while the
service held the port, died with a bare socket traceback and nothing else,
and a write refused for a stale token left no trace in the journal at all.
These drive the real Handler over a real socket where it matters, and check
the lines a person would go looking for.
"""

import errno
import io
import json
import logging
import os
import socket
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from tests.engine.test_gate import open_gate
from unittest import mock

from hydroc import server
from hydroc.core.models import Change
from hydroc.support import logs

TIMEOUT = 5


class FormatTest(unittest.TestCase):

    def test_priorities_are_syslog_s(self):
        self.assertEqual(logs.priority(logging.ERROR), 3)
        self.assertEqual(logs.priority(logging.WARNING), 4)
        self.assertEqual(logs.priority(logging.INFO), 6)
        self.assertEqual(logs.priority(logging.DEBUG), 7)

    def test_every_line_of_a_traceback_carries_the_priority(self):
        try:
            raise ValueError("boom")
        except ValueError:
            rec = logging.getLogger("hydroc.x").makeRecord(
                "hydroc.x", logging.ERROR, __file__, 1, "failed", (),
                __import__("sys").exc_info())
        lines = logs.JournalFormatter().format(rec).splitlines()
        self.assertEqual(lines[0], "<3>hydroc.x: failed")
        self.assertGreater(len(lines), 2)
        self.assertTrue(all(line.startswith("<3>") for line in lines))

    def test_the_journal_is_recognised_by_its_stream_not_its_variable(self):
        with tempfile.TemporaryFile() as fh:
            st = os.fstat(fh.fileno())
            with mock.patch.dict(os.environ,
                                 {"JOURNAL_STREAM": f"{st.st_dev}:{st.st_ino}"}):
                self.assertTrue(logs.under_journal(fh))
            with mock.patch.dict(os.environ, {"JOURNAL_STREAM": "1:2"}):
                self.assertFalse(logs.under_journal(fh))
        self.assertFalse(logs.under_journal(io.StringIO()))


class BindTest(unittest.TestCase):

    def taken(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        s.listen()
        self.addCleanup(s.close)
        return s.getsockname()[1]

    def test_a_taken_port_is_an_oserror_we_can_name(self):
        port = self.taken()
        with self.assertRaises(OSError) as cm:
            server.Server(("127.0.0.1", port), server.Handler)
        self.assertEqual(cm.exception.errno, errno.EADDRINUSE)

    def test_the_running_service_is_named_with_what_to_do(self):
        e = OSError(errno.EADDRINUSE, "Address already in use")
        with mock.patch.object(server, "unit_active", return_value=True):
            why = server.why_bind_failed(e, "127.0.0.1", 8781)
        self.assertIn("hydroc-server.service is already running", why)
        self.assertIn("systemctl restart hydroc-server", why)
        self.assertIn("journalctl -u hydroc-server", why)

    def test_another_holder_is_pointed_at(self):
        e = OSError(errno.EADDRINUSE, "Address already in use")
        with mock.patch.object(server, "unit_active", return_value=False):
            why = server.why_bind_failed(e, "127.0.0.1", 8781)
        self.assertIn("another process", why)
        self.assertIn("ss -ltnp", why)

    def test_main_says_why_and_starts_nothing(self):
        e = OSError(errno.EADDRINUSE, "Address already in use")
        starts = [mock.patch.object(t, "start") for t in
                  (server._tokens, server._button, server._sessions, server._power)]
        with mock.patch.object(server.logs, "setup"), \
                mock.patch.object(server, "banner"), \
                mock.patch.object(server, "unit_active", return_value=True), \
                mock.patch.object(server, "Server", side_effect=e), \
                mock.patch.object(server.threading, "excepthook"), \
                starts[0] as t0, starts[1] as t1, starts[2] as t2, starts[3] as t3, \
                self.assertLogs("hydroc.server", "ERROR") as cm:
            self.assertEqual(server.main(), 1)
        self.assertIn("already running", cm.output[0])
        for t in (t0, t1, t2, t3):
            t.assert_not_called()          # no token rewritten by a loser


class RequestLogTest(unittest.TestCase):

    def setUp(self):
        open_gate(self)
        self.srv = server.Server(("127.0.0.1", 0), server.Handler)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def request(self, route, payload=None, token=True):
        headers = {"Content-Type": "application/json"}
        if token is True:
            headers[server.apitoken.HEADER] = server._tokens.token
        elif token:
            headers[server.apitoken.HEADER] = token
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{route}",
            data=None if payload is None else json.dumps(payload).encode(),
            headers=headers, method="GET" if payload is None else "POST")
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def test_no_token_is_logged_as_such(self):
        with self.assertLogs("hydroc.server", "WARNING") as cm:
            status, _ = self.request("/api/apply", {}, token=None)
        self.assertEqual(status, 403)
        self.assertEqual(len(cm.output), 1)
        self.assertIn("no X-HydroControl-Token header", cm.output[0])

    def test_a_stale_token_says_to_reopen_the_window(self):
        with self.assertLogs("hydroc.server", "WARNING") as cm:
            status, _ = self.request("/api/apply", {}, token="0" * 64)
        self.assertEqual(status, 403)
        self.assertIn("stale", cm.output[0])
        self.assertIn("reopen the app window", cm.output[0])

    def test_an_apply_logs_each_change(self):
        changes = [Change("native_mode", "beast", "balanced"),
                   Change("gpu_power", None, 30, ok=False, error="EC said no")]
        with mock.patch.object(server, "load_profile", return_value=({}, "p")), \
                mock.patch.object(server, "save_profile", return_value="p"), \
                mock.patch.object(server._hw, "apply", return_value=changes), \
                mock.patch.object(server._hw, "normalize", side_effect=dict), \
                mock.patch.object(server._hw, "read_state", return_value={}), \
                self.assertLogs("hydroc.server", "INFO") as cm:
            status, body = self.request("/api/apply",
                                        {"settings": {"native_mode": "balanced"},
                                         "persist": True})
        self.assertEqual(status, 200)
        out = "\n".join(cm.output)
        self.assertIn("INFO:hydroc.server:apply: native_mode: 'beast' -> 'balanced'", out)
        self.assertIn("WARNING:hydroc.server:apply: gpu_power: None -> 30 FAILED (EC said no)",
                      out)

    def test_a_crash_is_a_500_with_the_reason_and_a_traceback(self):
        with mock.patch.object(server, "icc_fetch", side_effect=KeyError("panel")), \
                self.assertLogs("hydroc.server", "ERROR") as cm:
            status, body = self.request("/api/icc/fetch", {})
        self.assertEqual(status, 500)
        self.assertIn("KeyError", body["error"])
        self.assertIn("journalctl -u hydroc-server", body["error"])
        self.assertIn("Traceback", cm.output[0])

    def test_an_unreadable_profile_is_a_500_not_a_silent_hangup(self):
        with mock.patch.object(server, "load_profile",
                               side_effect=SystemExit("/etc/hydroc/profile.json: bad")), \
                self.assertLogs("hydroc.server", "ERROR"):
            status, body = self.request("/api/presets/delete", {"id": "user-x"})
        self.assertEqual(status, 500)
        self.assertIn("profile.json", body["error"])

    def test_a_reply_that_cant_be_encoded_is_still_a_500(self):
        with mock.patch.object(server, "icc_fetch", return_value={"x": object()}), \
                self.assertLogs("hydroc.server", "ERROR"):
            status, body = self.request("/api/icc/fetch", {})
        self.assertEqual(status, 500)
        self.assertIn("TypeError", body["error"])

    def test_a_failed_get_answers_too(self):
        with mock.patch.object(server._hw, "status", side_effect=RuntimeError("x")), \
                self.assertLogs("hydroc.server", "ERROR"):
            status, body = self.request("/api/status")
        self.assertEqual(status, 500)

    def test_a_client_hanging_up_is_not_an_error(self):
        h = server.Handler.__new__(server.Handler)
        h.requestline = "GET /api/lpp HTTP/1.1"

        def hang_up():
            raise BrokenPipeError(32, "Broken pipe")
        with self.assertLogs("hydroc.server", "DEBUG") as cm:
            self.assertFalse(h._guarded(hang_up))
        self.assertEqual([r.levelno for r in cm.records], [logging.DEBUG])


class ThreadDeathTest(unittest.TestCase):

    def test_a_dying_thread_is_logged_even_on_systemexit(self):
        with mock.patch.object(threading, "excepthook", server._thread_died), \
                self.assertLogs("hydroc.server", "ERROR") as cm:
            t = threading.Thread(target=lambda: (_ for _ in ()).throw(
                SystemExit("profile unreadable")), name="watcher")
            t.start()
            t.join()
        self.assertIn("thread watcher died: SystemExit: profile unreadable",
                      cm.output[0])


if __name__ == "__main__":
    unittest.main()
