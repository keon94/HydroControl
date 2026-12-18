# SPDX-License-Identifier: MIT
"""Cross-site POSTs to a root daemon.

Binding to loopback is not an access control. This daemon runs as root, and
its POST routes write non-volatile EFI variables (/api/gpu/set) and shell out
to the installer (/api/repair). Any page the owner visits can POST to
127.0.0.1 from their browser, and the two-gate design on /api/gpu/set is no
obstacle to a page that sets both gates.

A browser always sends Origin on a cross-origin POST and cannot suppress it.
A missing Origin is allowed on purpose: curl and this project's own scripts
do not send one, and an attacker who can already run curl here does not need
the daemon.
"""

import http.client
import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request
from unittest import mock

from hydroc.security import apitoken
from hydroc.server import guard
from hydroc.server.consts_server import PORT
from hydroc.server.routes import performance
from tests.engine.daemon_stub import make_daemon, serve


class OriginTest(unittest.TestCase):

    def setUp(self):
        self.d = make_daemon()
        self.port = serve(self, self.d)

    def post(self, route, payload, headers=None, data=None):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{route}",
            data=json.dumps(payload).encode() if data is None else data,
            headers={"Content-Type": "application/json",
                     apitoken.HEADER: self.d.tokens.token, **(headers or {})},
            method="POST")
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read() or b"{}")
            except ValueError:
                return e.code, {}

    def test_a_foreign_origin_is_refused(self):
        with mock.patch.object(performance.gpumode, "set_mode") as m:
            status, body = self.post("/api/gpu/set",
                                     {"mode": "igpu", "confirm": True},
                                     {"Origin": "https://evil.example"})
        self.assertEqual(status, 403)
        self.assertIn("evil.example", body.get("error", ""))
        m.assert_not_called()

    def test_the_firmware_write_never_runs_on_a_refused_request(self):
        """The assertion that matters: refusal happens before routing, so no
        handler sees the payload."""
        with mock.patch.object(performance.gpumode, "set_mode") as m:
            self.post("/api/gpu/set", {"mode": "igpu", "confirm": True},
                      {"Origin": "http://127.0.0.1:1"})
        m.assert_not_called()

    def test_our_own_origin_is_accepted(self):
        with mock.patch.object(performance.gpumode, "set_mode",
                               return_value={"ok": True, "changed": True, "mode": "igpu",
                                             "message": "written"}) as m:
            status, _ = self.post("/api/gpu/set",
                                  {"mode": "igpu", "confirm": True},
                                  {"Origin": f"http://127.0.0.1:{self.port}"})
        self.assertEqual(status, 200)
        m.assert_called_once()

    def test_no_origin_is_accepted_so_curl_keeps_working(self):
        with mock.patch.object(performance.gpumode, "set_mode",
                               return_value={"ok": True, "changed": True, "mode": "igpu",
                                             "message": "written"}) as m:
            status, _ = self.post("/api/gpu/set",
                                  {"mode": "igpu", "confirm": True})
        self.assertEqual(status, 200)
        m.assert_called_once()

    def test_a_rebinding_host_is_refused(self):
        """A name that resolves to 127.0.0.1 still arrives with its own Host,
        which is what makes this worth checking separately from Origin."""
        with mock.patch.object(performance.gpumode, "set_mode") as m:
            status, body = self.post("/api/gpu/set",
                                     {"mode": "igpu", "confirm": True},
                                     {"Host": "attacker.example"})
        self.assertEqual(status, 403)
        self.assertIn("Host", body.get("error", ""))
        m.assert_not_called()

    def test_a_rebinding_host_reads_nothing_either(self):
        """A page on a name rebound to 127.0.0.1 is same-origin to itself, so
        the browser lets it read what it fetches: the readings and the page
        are refused it too, not only the POSTs."""
        for path in ("/api/status", "/api/state", "/", "/index.html"):
            with self.subTest(path):
                conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
                self.addCleanup(conn.close)
                conn.request("GET", path, headers={"Host": f"attacker.example:{self.port}"})
                r = conn.getresponse()
                body = json.loads(r.read())
                self.assertEqual(r.status, 403)
                self.assertIn("Host", body["error"])

    def test_the_page_and_readings_are_served_to_its_own_host(self):
        for host in (f"127.0.0.1:{self.port}", f"localhost:{self.port}"):
            with self.subTest(host):
                conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
                self.addCleanup(conn.close)
                conn.request("GET", "/api/health", headers={"Host": host})
                self.assertEqual(conn.getresponse().status, 200)

    def test_the_check_follows_the_port_actually_bound(self):
        """Deriving it from the PORT constant refuses every request on any
        other port, which is every test and any alternate binding."""
        self.assertNotEqual(self.port, PORT)
        hosts, origins = guard.allowed(self.port)
        self.assertIn(f"127.0.0.1:{self.port}", hosts)
        self.assertIn(f"http://127.0.0.1:{self.port}", origins)
        with mock.patch.object(performance.gpumode, "set_mode",
                               return_value={"ok": True, "changed": True, "mode": "igpu",
                                             "message": "written"}):
            status, _ = self.post("/api/gpu/set", {"mode": "igpu", "confirm": True},
                                  {"Host": f"127.0.0.1:{self.port}"})
        self.assertEqual(status, 200)

    def test_a_body_not_said_to_be_json_is_refused(self):
        """What a page elsewhere can send without asking first: a form or
        text/plain POST. Refused before the route sees it."""
        with mock.patch.object(performance.gpumode, "set_mode") as m:
            status, body = self.post("/api/gpu/set", None,
                                     {"Content-Type": "text/plain"},
                                     data=b'{"mode": "igpu", "confirm": true}')
        self.assertEqual(status, 400)
        self.assertIs(body.get("ok"), False)
        m.assert_not_called()

    def test_a_malformed_body_is_a_400_saying_so(self):
        with mock.patch.object(performance.gpumode, "set_mode") as m:
            status, body = self.post("/api/gpu/set", None, data=b'{"mode": ')
        self.assertEqual(status, 400)
        self.assertIs(body.get("ok"), False)
        self.assertIn("bad request", body.get("error", ""))
        m.assert_not_called()


class StaticFileContainmentTest(unittest.TestCase):
    """The page is served from web/, and nothing beside it: not a sibling
    directory whose name starts the same (web_secret, which a startswith
    check lets through), nor anything up a "..", spelt out or escaped."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for rel, text in (("web/legacy/index.html", "<p>page</p>"),
                          ("web/dist/index.html", "<p>next page</p>"),
                          ("web_secret/x.html", "secret"), ("secret.txt", "secret")):
            path = os.path.join(tmp.name, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as fh:
                fh.write(text)
        self.port = serve(self, make_daemon(ui_dir=os.path.join(tmp.name, "web")))

    def get(self, path):
        """GET `path` as written: http.client sends it unnormalised."""
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        self.addCleanup(conn.close)
        conn.request("GET", path)
        r = conn.getresponse()
        return r.status, r.read()

    def test_the_page_is_served(self):
        status, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn(b"page", body)

    def test_the_new_page_is_served_under_next(self):
        status, body = self.get("/next/")
        self.assertEqual(status, 200)
        self.assertIn(b"next page", body)

    def test_nothing_outside_the_ui_dir_is(self):
        for path in ("/../web_secret/x.html", "/../secret.txt", "/next/../../secret.txt",
                     "/next/%2e%2e/legacy/../../secret.txt",
                     "/%2e%2e/web_secret/x.html", "/%2e%2e/secret.txt",
                     "/..%2fsecret.txt"):
            with self.subTest(path):
                status, body = self.get(path)
                self.assertEqual(status, 404)
                self.assertNotIn(b"secret", body)


if __name__ == "__main__":
    unittest.main()
