# SPDX-License-Identifier: MIT
"""Only root and the user at the keyboard can change the hardware.

The Origin and Host checks stop web pages, but a local process sends no Origin
at all, and loopback is shared by every account and sandboxed app on the
machine. Every POST now needs the token the daemon hands to seat0's active
user (engine/security/apitoken.py). These drive the daemon's app as a client would.
"""

import os
import stat
import tempfile
import threading
import unittest
from unittest import mock

from engine.security import apitoken
from engine.server.routes import performance
from engine.support.sampled import Sampled
from tests.engine.daemon_stub import client, make_daemon


class TokenRouteTest(unittest.TestCase):

    def setUp(self):
        self.d = make_daemon()
        self.client = client(self.d, token=False)

    def post(self, route, payload, token=None):
        headers = {} if token is None else {apitoken.HEADER: token}
        r = self.client.post(route, json=payload, headers=headers)
        return r.status_code, r.json()

    def test_no_token_is_refused_before_the_route_runs(self):
        with mock.patch.object(performance.gpumode, "set_mode") as m:
            code, body = self.post("/api/gpu/set",
                                   {"mode": "igpu", "confirm": True,
                                    "acknowledge_risks": True})
        self.assertEqual(code, 403)
        self.assertIs(body["token"], False)
        m.assert_not_called()

    def test_a_wrong_token_is_refused(self):
        with mock.patch.object(performance.gpumode, "set_mode") as m:
            code, _ = self.post("/api/gpu/set", {"mode": "igpu"}, token="0" * 64)
        self.assertEqual(code, 403)
        m.assert_not_called()

    def test_the_right_token_reaches_the_route(self):
        with mock.patch.object(performance.gpumode, "set_mode",
                               return_value={"ok": True, "changed": True, "mode": "igpu",
                                             "message": "written"}) as m:
            code, _ = self.post("/api/gpu/set", {"mode": "igpu"},
                                token=self.d.tokens.token)
        self.assertEqual(code, 200)
        m.assert_called_once()

    def test_what_the_tools_said_needs_the_token(self):
        """A failed tool's output is what a program run as root printed:
        the window has it, nothing else on the machine does."""
        self.assertEqual(self.client.get("/api/tools/runs").status_code, 403)
        r = self.client.get("/api/tools/runs", headers={apitoken.HEADER: self.d.tokens.token})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"ok": True, "runs": {}})

    def test_get_needs_no_token(self):
        self.d.ec_telemetry = Sampled(lambda: {"cpu_temp_c": 50})
        r = self.client.get("/api/telemetry")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["sensors"]["cpu_temp_c"], 50)


class TokenKeeperTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.seat = os.path.join(self.tmp.name, "seat0")
        self.path = os.path.join(self.tmp.name, "run", "token")

    def active(self, uid):
        with open(self.seat, "w") as fh:
            fh.write(f"ACTIVE=4\nACTIVE_UID={uid}\n")

    def test_seat_uid_reads_logind(self):
        self.active(1000)
        self.assertEqual(apitoken.seat_uid(self.seat), 1000)
        self.assertIsNone(apitoken.seat_uid("/nonexistent/seat0"))

    def test_the_file_is_the_owners_alone_and_reads_back(self):
        k = apitoken.TokenKeeper(path=self.path, seat=self.seat)
        k.refresh()
        st = os.stat(self.path)
        self.assertEqual(stat.S_IMODE(st.st_mode), 0o400)
        with mock.patch.object(apitoken, "TOKEN_PATH", self.path):
            self.assertEqual(apitoken.read_token(), k.token)

    def test_a_new_user_at_the_keyboard_gets_a_new_token(self):
        # As root the uid comes from the seat; the write itself is not under
        # test here (it needs root to chown).
        k = apitoken.TokenKeeper(path=self.path, seat=self.seat)
        with mock.patch.object(apitoken.os, "geteuid", return_value=0), \
             mock.patch.object(k, "_write") as w, \
             mock.patch.object(apitoken.os.path, "exists", return_value=True):
            self.active(947)                 # the greeter
            k.refresh()
            first = k.token
            k.refresh()
            self.assertEqual(k.token, first, "same user, same token")
            self.active(1000)                # someone logs in
            k.refresh()
        self.assertNotEqual(k.token, first)
        self.assertFalse(k.check(first))
        self.assertEqual(w.call_args_list[-1].args, (1000,))

    def test_it_starts_as_a_thread(self):
        # The daemon calls start(), not refresh(): an attribute that
        # shadows threading.Thread's own once broke it at startup.
        k = apitoken.TokenKeeper(path=self.path, seat=self.seat)
        k.POLL = 0.05
        k.start()
        self.addCleanup(k.join, 2)
        self.addCleanup(k.stop)
        for _ in range(100):
            if os.path.exists(self.path):
                break
            threading.Event().wait(0.02)
        with open(self.path) as fh:
            self.assertEqual(fh.read().strip(), k.token)

    def test_a_restarted_daemon_keeps_the_token_an_open_window_holds(self):
        first = apitoken.TokenKeeper(path=self.path, seat=self.seat)
        first.refresh()
        again = apitoken.TokenKeeper(path=self.path, seat=self.seat)
        again.refresh()
        self.assertEqual(again.token, first.token)
        self.assertTrue(again.check(first.token))

    def test_it_says_whether_it_kept_or_wrote_the_token(self):
        with self.assertLogs("openchassis.token", "INFO") as cm:
            apitoken.TokenKeeper(path=self.path, seat=self.seat).refresh()
            apitoken.TokenKeeper(path=self.path, seat=self.seat).refresh()
        self.assertIn(f"token written to {self.path}", cm.output[0])
        self.assertIn(f"kept the token already in {self.path}", cm.output[1])

    def test_a_write_that_fails_is_logged_once(self):
        os.makedirs(self.path)                  # a directory where the file goes
        k = apitoken.TokenKeeper(path=self.path, seat=self.seat)
        with self.assertLogs("openchassis.token", "ERROR") as cm:
            k.refresh()
            k.refresh()
        self.assertEqual(len(cm.output), 1)
        self.assertIn("can't write the token", cm.output[0])
        self.assertIsNotNone(k.error)

    def test_a_file_it_cant_trust_is_replaced(self):
        def planted(text, mode=0o400):
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            if os.path.lexists(self.path):
                os.chmod(self.path, 0o600)
                os.unlink(self.path)
            with open(self.path, "w") as fh:
                fh.write(text)
            os.chmod(self.path, mode)
        good = "ab" * 32
        for name, text, mode in (("readable by others", good, 0o444),
                                 ("not a token", "hello", 0o400),
                                 ("too short", "ab" * 8, 0o400)):
            with self.subTest(name):
                planted(text, mode)
                k = apitoken.TokenKeeper(path=self.path, seat=self.seat)
                k.refresh()
                self.assertNotEqual(k.token, good)
                with open(self.path) as fh:
                    self.assertEqual(fh.read().strip(), k.token)

    def test_a_link_is_never_followed(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        target = os.path.join(self.tmp.name, "elsewhere")
        with open(target, "w") as fh:
            fh.write("cd" * 32)
        os.chmod(target, 0o400)
        os.symlink(target, self.path)
        k = apitoken.TokenKeeper(path=self.path, seat=self.seat)
        k.refresh()
        self.assertNotEqual(k.token, "cd" * 32)

    def test_another_users_file_is_not_adopted(self):
        k = apitoken.TokenKeeper(path=self.path, seat=self.seat)
        k.refresh()
        self.active(os.getuid() + 1)
        root = apitoken.TokenKeeper(path=self.path, seat=self.seat)
        with mock.patch.object(apitoken.os, "geteuid", return_value=0), \
             mock.patch.object(root, "_write"):
            root.refresh()
        self.assertNotEqual(root.token, k.token)

    def test_check_rejects_empty_and_wrong(self):
        k = apitoken.TokenKeeper(path=self.path, seat=self.seat)
        self.assertFalse(k.check(None))
        self.assertFalse(k.check(""))
        self.assertFalse(k.check(k.token[:-1] + "x"))
        self.assertTrue(k.check(k.token))


class SampledTest(unittest.TestCase):

    def test_clients_share_one_read_per_interval(self):
        now = [100.0]
        reads = []
        s = Sampled(lambda: reads.append(1) or len(reads),
                           max_age=0.9, clock=lambda: now[0])
        self.assertEqual([s.get() for _ in range(5)], [1] * 5)
        now[0] += 0.5
        self.assertEqual(s.get(), 1)
        now[0] += 0.5
        self.assertEqual(s.get(), 2)
        self.assertEqual(len(reads), 2)

    def test_concurrent_clients_wait_for_the_read_in_flight(self):
        gate = threading.Event()
        reads = []

        def slow():
            reads.append(1)
            gate.wait(2)
            return "v"

        s = Sampled(slow, max_age=10)
        out = []
        ts = [threading.Thread(target=lambda: out.append(s.get())) for _ in range(4)]
        for t in ts:
            t.start()
        gate.set()
        for t in ts:
            t.join(3)
        self.assertEqual(out, ["v"] * 4)
        self.assertEqual(len(reads), 1)


if __name__ == "__main__":
    unittest.main()
