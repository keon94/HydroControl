# SPDX-License-Identifier: MIT
"""The daemon says what it is doing, and why when it can't.

This exists because a second copy of the daemon, started by hand while the
service held the port, died with a bare socket traceback and nothing else,
and a write refused for a stale token left no trace in the journal at all.
These drive the real app, over a real socket where it matters, and check
the lines a person would go looking for.
"""

import errno
import io
import logging
import os
import socket
import tempfile
import threading
import time
import unittest
import urllib.request
from unittest import mock

from engine.core.models import Change
from engine.security import apitoken
from engine.server import main
from engine.server.daemon import Daemon
from engine.server.routes import desk, logstream
from engine.support import logs
from tests.engine.daemon_stub import client, make_daemon, serve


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
            rec = logging.getLogger("openchassis.x").makeRecord(
                "openchassis.x", logging.ERROR, __file__, 1, "failed", (),
                __import__("sys").exc_info())
        lines = logs.JournalFormatter().format(rec).splitlines()
        self.assertEqual(lines[0], "<3>openchassis.x: failed")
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
            main.bind("127.0.0.1", port)
        self.assertEqual(cm.exception.errno, errno.EADDRINUSE)

    def test_the_running_service_is_named_with_what_to_do(self):
        e = OSError(errno.EADDRINUSE, "Address already in use")
        with mock.patch.object(main, "unit_active", return_value=True):
            why = main.why_bind_failed(e, "127.0.0.1", 8781)
        self.assertIn("openchassis-server.service is already running", why)
        self.assertIn("systemctl restart openchassis-server", why)
        self.assertIn("journalctl -u openchassis-server", why)

    def test_another_holder_is_pointed_at(self):
        e = OSError(errno.EADDRINUSE, "Address already in use")
        with mock.patch.object(main, "unit_active", return_value=False):
            why = main.why_bind_failed(e, "127.0.0.1", 8781)
        self.assertIn("another process", why)
        self.assertIn("ss -ltnp", why)

    def test_main_says_why_and_starts_nothing(self):
        e = OSError(errno.EADDRINUSE, "Address already in use")
        daemon = mock.Mock(ui_dir=os.path.dirname(__file__))
        with mock.patch.object(main.logs, "setup"), \
                mock.patch.object(main, "_log_uvicorn"), \
                mock.patch.object(main, "Daemon", return_value=daemon), \
                mock.patch.object(main, "banner"), \
                mock.patch.object(main, "unit_active", return_value=True), \
                mock.patch.object(main, "bind", side_effect=e), \
                mock.patch.object(main, "serve") as serve_, \
                mock.patch.object(main.threading, "excepthook"), \
                self.assertLogs("openchassis.server", "ERROR") as cm:
            self.assertEqual(main.main(), 1)
        self.assertIn("already running", cm.output[0])
        serve_.assert_not_called()
        daemon.add_services.assert_not_called()
        daemon.services.start.assert_not_called()    # no token rewritten by a loser

    def test_building_the_daemon_starts_nothing(self):
        """main() builds it before it binds: a loser must not have started
        the token keeper, the profile button or anything else by then."""
        from engine.battery.watcher import PowerWatcher
        from engine.dock.service import DockService
        from engine.keyboard.lockkeys import SessionWatcher
        from engine.performance.button import ProfileButton
        from engine.security.apitoken import TokenKeeper
        starts = [mock.patch.object(c, "start") for c in
                  (TokenKeeper, ProfileButton, SessionWatcher, PowerWatcher, DockService)]
        for p in starts:
            m = p.start()
            self.addCleanup(p.stop)
            self.addCleanup(m.assert_not_called)
        Daemon()


class RequestLogTest(unittest.TestCase):

    def setUp(self):
        self.d = make_daemon()

    def request(self, route, payload=None, token=True):
        c = client(self.d, token=token is True)
        headers = {apitoken.HEADER: token} if isinstance(token, str) else {}
        r = (c.get(route) if payload is None else
             c.post(route, json=payload, headers=headers))
        return r.status_code, r.json()

    def test_no_token_is_logged_as_such(self):
        with self.assertLogs("openchassis.server", "WARNING") as cm:
            status, _ = self.request("/api/apply", {}, token=None)
        self.assertEqual(status, 403)
        self.assertEqual(len(cm.output), 1)
        self.assertIn("no X-OpenChassis-Token header", cm.output[0])

    def test_a_stale_token_says_to_reopen_the_window(self):
        with self.assertLogs("openchassis.server", "WARNING") as cm:
            status, _ = self.request("/api/apply", {}, token="0" * 64)
        self.assertEqual(status, 403)
        self.assertEqual(len(cm.output), 1)          # a refusal, said once
        self.assertIn("stale", cm.output[0])
        self.assertIn("reopen the app window", cm.output[0])

    def test_a_post_that_works_is_a_line_at_info(self):
        with self.assertLogs("openchassis.server", "INFO") as cm:
            status, _ = self.request("/api/charge-estimate", {"samples": 5})
        self.assertEqual(status, 200)
        self.assertIn("INFO:openchassis.server:POST /api/charge-estimate -> 200", cm.output)

    def test_a_post_that_fails_is_a_warning_with_its_error(self):
        with self.assertLogs("openchassis.server", "WARNING") as cm:
            status, _ = self.request("/api/locks", {"lock": "scroll"})
        self.assertEqual(status, 400)
        self.assertIn("POST /api/locks -> 400: bad request: lock: Input should be 'num' or 'caps'",
                      cm.output[-1])

    def test_an_apply_logs_each_change(self):
        changes = [Change("native_mode", "beast", "balanced"),
                   Change("gpu_power", None, 30, ok=False, error="EC said no")]
        hw = self.d.hw
        with mock.patch.object(hw, "apply", return_value=changes), \
                mock.patch.object(hw, "normalize", side_effect=dict), \
                mock.patch.object(hw, "read_state", return_value={}), \
                self.assertLogs("openchassis.server", "INFO") as cm:
            status, body = self.request("/api/apply",
                                        {"settings": {"native_mode": "balanced"},
                                         "persist": True})
        self.assertEqual(status, 200)
        out = "\n".join(cm.output)
        self.assertIn("INFO:openchassis.server:apply: native_mode: 'beast' -> 'balanced'", out)
        self.assertIn("WARNING:openchassis.server:apply: gpu_power: None -> 30 FAILED (EC said no)",
                      out)
        self.assertEqual(self.d.profiles.profile, {"native_mode": "balanced"})

    def test_a_crash_is_a_500_with_the_reason_and_a_traceback(self):
        with mock.patch.object(desk.machine, "peripherals", side_effect=KeyError("panel")), \
                self.assertLogs("openchassis.server", "ERROR") as cm:
            status, body = self.request("/api/icc/fetch", {})
        self.assertEqual(status, 500)
        self.assertIn("KeyError", body["error"])
        self.assertIn("journalctl -u openchassis-server", body["error"])
        self.assertIn("Traceback", cm.output[0])

    def test_an_unreadable_profile_is_a_500_not_a_silent_hangup(self):
        bad = SystemExit("/etc/openchassis/profile.json: bad")
        self.d.profiles.load = mock.Mock(side_effect=bad)
        self.d.profiles.update = mock.Mock(side_effect=bad)
        with self.assertLogs("openchassis.server", "ERROR"):
            status, body = self.request("/api/presets/delete", {"id": "user-x"})
        self.assertEqual(status, 500)
        self.assertIn("SystemExit", body["error"])
        self.assertIn("profile.json", body["error"])

    def test_a_reply_that_cant_be_encoded_is_still_a_500(self):
        with mock.patch.object(desk.colorprofile, "status", return_value={"x": object()}), \
                self.assertLogs("openchassis.server", "ERROR"):
            status, body = self.request("/api/icc")
        self.assertEqual(status, 500)
        self.assertIn("the daemon failed", body["error"])

    def test_a_failed_get_answers_too(self):
        with mock.patch.object(self.d.hw, "status", side_effect=RuntimeError("x")), \
                self.assertLogs("openchassis.server", "ERROR"):
            status, body = self.request("/api/status")
        self.assertEqual(status, 500)
        self.assertIs(body["ok"], False)


class HangUpTest(unittest.TestCase):

    def test_a_client_hanging_up_is_not_an_error(self):
        """Closing the window ends its log stream mid-reply: routine."""
        p = mock.patch.object(logstream, "LOG_KEEPALIVE_S", 0.2)
        p.start()
        self.addCleanup(p.stop)
        d = make_daemon()
        port = serve(self, d)
        with self.assertNoLogs("openchassis.server", "ERROR"), \
                self.assertNoLogs("uvicorn", "ERROR"):
            req = urllib.request.Request(f"http://127.0.0.1:{port}/api/logs/stream",
                                         headers={apitoken.HEADER: d.tokens.token})
            urllib.request.urlopen(req, timeout=5).close()
            time.sleep(0.6)                   # a keepalive or two into the void


class ThreadDeathTest(unittest.TestCase):

    def test_a_dying_thread_is_logged_even_on_systemexit(self):
        with mock.patch.object(threading, "excepthook", main.thread_died), \
                self.assertLogs("openchassis.server", "ERROR") as cm:
            t = threading.Thread(target=lambda: (_ for _ in ()).throw(
                SystemExit("profile unreadable")), name="watcher")
            t.start()
            t.join()
        self.assertIn("thread watcher died: SystemExit: profile unreadable",
                      cm.output[0])


if __name__ == "__main__":
    unittest.main()
