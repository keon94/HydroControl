# SPDX-License-Identifier: MIT
"""POST routes must answer.

This exists because /api/gpu/set once read the request body twice. The second
read blocks forever: the client has already sent exactly Content-Length bytes
and is waiting on a reply, so rfile.read() never returns. The daemon stayed
healthy and every GET kept working -- only that one route wedged, and the app
sat on "writing firmware..." with no error and no timeout. Nothing was written,
which is the only reason it was harmless.

No unit test on set_mode() could have caught it, because the handler never got
as far as calling set_mode. So these drive the real app over a real socket
and assert only that a reply arrives.
"""

import json
import unittest
import urllib.error
import urllib.request
from types import SimpleNamespace
from unittest import mock

from engine.dock import profiles as dock_profiles
from engine.security import apitoken
from engine.server.routes import performance
from tests.engine.daemon_stub import make_daemon, serve

DOCK = SimpleNamespace(fan_range=(0, 100), pump_modes=("off", "low", "max"),
                      pump_off="off")
TIMEOUT = 5          # generous; the bug hung forever, it does not hang briefly


class PostRoutesAnswerTest(unittest.TestCase):

    def setUp(self):
        self.d = make_daemon()
        self.port = serve(self, self.d)

    def post(self, route, payload):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{route}",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json",
                     apitoken.HEADER: self.d.tokens.token},
            method="POST")
        def decode(raw):
            try:
                return json.loads(raw or b"{}")
            except ValueError:
                return {}
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                return r.status, decode(r.read())
        except urllib.error.HTTPError as e:            # a reply is still a reply
            return e.code, decode(e.read())

    def test_the_dock_profile_in_force_goes_to_the_sidecar_as_saved(self):
        """A null is the system's and must reach the sidecar as one, not be
        dropped as "nothing given"."""
        curve = {"points": [[30, 40]], "hysteresis_c": 3}
        self.d.profiles.profile[dock_profiles.LAST_KEY] = "Cool"
        with mock.patch.object(self.d.dock_profiles, "_adapter", return_value=DOCK), \
                mock.patch.object(self.d.dock, "call", return_value={"ok": True}) as m:
            status, body = self.post("/api/dock/profiles/save",
                                     {"name": "Cool", "fan": curve, "pump": None})
        self.assertEqual(status, 200, body)
        self.assertTrue(body.get("live"), body)
        m.assert_called_once_with({"op": "curves", "fan": curve, "pump": None}, mock.ANY)

    def test_fan_profiles_are_applied_by_presets_only(self):
        # there's no /api/fan/profiles/apply; /api/dock/curves is gone
        self.assertIn(self.post("/api/fan/profiles/apply", {"name": "quiet"})[0],
                      (404, 405))
        self.assertIn(self.post("/api/dock/curves", {"fan": None, "pump": None})[0],
                      (404, 405))                  # 405: the page's own GET-only routes

    def test_dock_prime_starts_or_cancels_the_fill_routine(self):
        with mock.patch.object(self.d, "ask_dock", return_value={"ok": True, "running": True}) as m:
            self.post("/api/dock/prime", {})
            self.post("/api/dock/prime", {"cancel": True})
        self.assertEqual([c.args[0] for c in m.call_args_list],
                         [{"op": "prime"}, {"op": "prime_cancel"}])

    def test_dock_light_goes_to_the_dock_service_as_given(self):
        with mock.patch.object(self.d, "ask_dock", return_value={"ok": True, "running": True}) as m:
            status, _ = self.post("/api/dock/light", {"effect": "breathe", "color": "#00B8FF"})
        self.assertEqual(status, 200)
        m.assert_called_once_with({"op": "light", "effect": "breathe", "color": "#00B8FF"})

    def test_a_key_the_route_doesnt_take_is_refused_and_nothing_sent(self):
        with mock.patch.object(self.d, "ask_dock", return_value={"ok": True, "running": True}) as m:
            status, body = self.post("/api/dock/light", {"effect": "breathe", "x": 1})
        self.assertEqual(status, 400)
        self.assertIn("x: Extra inputs are not permitted", body["error"])
        m.assert_not_called()

    def test_dock_address_goes_to_the_dock_service(self):
        with mock.patch.object(self.d, "ask_dock", return_value={"ok": True, "running": True}) as m:
            status, _ = self.post("/api/dock/address", {"address": "eb:e8:ba:43:ba:17"})
        self.assertEqual(status, 200)
        m.assert_called_once_with({"op": "address", "address": "eb:e8:ba:43:ba:17"})

    def test_dock_address_none_unpins(self):
        with mock.patch.object(self.d, "ask_dock", return_value={"ok": True, "running": True}) as m:
            status, _ = self.post("/api/dock/address", {"address": None})
        self.assertEqual(status, 200)
        m.assert_called_once_with({"op": "address", "address": None})

    def test_a_dock_address_that_isnt_one_is_refused_and_nothing_sent(self):
        with mock.patch.object(self.d, "ask_dock", return_value={"ok": True, "running": True}) as m:
            status, body = self.post("/api/dock/address", {"address": "EB:E8:BA:43:BA"})
        self.assertEqual(status, 400)
        self.assertIn("address", body["error"])
        m.assert_not_called()

    def test_gpu_set_replies(self):
        with mock.patch.object(performance.gpumode, "set_mode",
                               return_value={"ok": True, "changed": True, "mode": "dynamic",
                                             "message": "written"}) as m:
            status, body = self.post("/api/gpu/set",
                                     {"mode": "dynamic", "confirm": True})
        self.assertEqual(status, 200)
        self.assertTrue(body.get("ok"))
        m.assert_called_once_with("dynamic", confirm=True, acknowledge_risks=False)

    def test_gpu_set_passes_the_body_through(self):
        """The payload must survive -- a hang was not the only way to lose it."""
        with mock.patch.object(performance.gpumode, "set_mode",
                               return_value={"ok": True}) as m:
            self.post("/api/gpu/set", {"mode": "igpu", "confirm": True})
        m.assert_called_once_with("igpu", confirm=True, acknowledge_risks=False)

    def test_gpu_set_without_confirm_is_refused_not_hung(self):
        with mock.patch.object(performance.gpumode, "set_mode",
                               side_effect=performance.gpumode.GpuModeError("needs confirm")):
            status, body = self.post("/api/gpu/set", {"mode": "igpu"})
        self.assertEqual(status, 400)
        self.assertIn("confirm", body.get("error", ""))

    def test_firmware_error_is_reported_not_hung(self):
        with mock.patch.object(performance.gpumode, "set_mode",
                               side_effect=OSError("EIO")):
            status, body = self.post("/api/gpu/set", {"mode": "igpu", "confirm": True})
        self.assertEqual(status, 500)
        self.assertIn("firmware write failed", body.get("error", ""))

    def test_unknown_post_route_replies(self):
        """No route: the page's mount answers, and it takes only GETs."""
        status, _ = self.post("/api/nonesuch", {})
        self.assertEqual(status, 405)


if __name__ == "__main__":
    unittest.main()
