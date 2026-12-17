# SPDX-License-Identifier: MIT
"""CPU power, GPU power and fan curves: each the system's until the user
takes it (hardware.GROUPS), and fan boost beside them.

The rules under test:
- a group that's the system's (switch on, or unset) is never written and
  never drift, so other software can drive it;
- it's released once, on the change that switches it back, and only then;
- the user's values are written again after a mode change, which may have
  reset them; fan boost straight after the mode, which may have cleared
  it, and ahead of the groups, which a boost change may reset as a mode
  change does (and likewise a release);
- a value that can't be read back is written on every apply and is never
  drift;
- a bad fan curve never reaches the machine.
"""

import unittest
from unittest import mock

from hydroc.core import hardware, machine
from hydroc.core.hardware import GROUPS, Hardware
from hydroc.fans import curves as fans, status as fanstatus
from hydroc.performance import power
from tests.engine.test_gate import open_gate
from tests.engine.stub_machine import CURVE, NoModes, StubPower, detected
from vendors.models import FanCurves, FanPoint
from vendors.protocols import CAPABILITY_METHODS, check_class

CURVE_L = [list(p) for p in CURVE]
MINE = {"cpu_power_system": False, "cpu_power_w": {"sustained": 90, "short": 110},
        "gpu_power_system": False, "gpu_ctgp_offset": 10,
        "fan_curve_system": False, "fan_curve_cpu": CURVE_L, "fan_curve_gpu": CURVE_L}
SYSTEM = {**MINE, "cpu_power_system": True, "gpu_power_system": True,
          "fan_curve_system": True}


class Base(unittest.TestCase):

    def setUp(self):
        p = mock.patch.object(hardware.gpumode, "status", return_value={})
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(machine.pin, machine.UNIDENTIFIED)
        self.m = self.pin(StubPower())
        self.hw = Hardware()

    def pin(self, m):
        machine.pin(detected(m))
        return m

    def apply(self, desired, **kw):
        return self.hw.apply(desired, **kw)


class Reading(Base):

    def test_the_groups_read_back(self):
        self.m.gpu, self.m.cpu, self.m.boost = 5, {"sustained": 80}, True
        self.m.curves = {"cpu": tuple(FanPoint(*p) for p in CURVE)}
        st = self.hw.read_state()
        self.assertEqual(st["fan_boost"], True)
        self.assertEqual(st["gpu_ctgp_offset"], 5)
        self.assertEqual(st["cpu_power_w"], {"sustained": 80})
        self.assertEqual(st["fan_curve_cpu"], CURVE_L)
        self.assertIsNone(st["fan_curve_gpu"])

    def test_the_firmwares_own_read_as_none(self):
        st = self.hw.read_state()
        self.assertIsNone(st["gpu_ctgp_offset"])
        self.assertIsNone(st["cpu_power_w"])

    def test_limits_that_cant_be_read_back_are_absent(self):
        self.pin(StubPower(readable=False))
        self.assertNotIn("cpu_power_w", self.hw.read_state())

    def test_a_machine_without_them_reports_none(self):
        self.pin(NoModes())
        st = self.hw.read_state()
        for k in ("fan_boost", "cpu_power_w", "gpu_ctgp_offset", "fan_curve_cpu"):
            self.assertNotIn(k, st)


class SystemsOwn(Base):

    def test_nothing_is_written_while_the_system_has_them(self):
        self.assertEqual(self.apply(SYSTEM), [])
        self.assertEqual(self.m.log, [])

    def test_unset_is_the_systems(self):
        values = {k: v for k, v in MINE.items() if not k.endswith("_system")}
        self.assertEqual(self.apply(values), [])
        self.assertEqual(self.m.log, [])

    def test_nor_are_they_drift(self):
        self.m.gpu, self.m.cpu = 20, {"sustained": 50}      # someone else's
        self.assertEqual(self.hw.drift(SYSTEM), {})

    def test_another_tools_values_are_not_released_at_boot(self):
        self.m.gpu = 20
        self.apply(SYSTEM)                                  # no previous: a boot
        self.assertEqual(self.m.gpu, 20)
        self.assertEqual(self.m.log, [])


class UsersOwn(Base):

    def test_written_in_order(self):
        changes = self.apply(MINE)
        self.assertTrue(all(c.ok for c in changes), changes)
        self.assertEqual([e[0] for e in self.m.log], ["cpu", "gpu", "curves"])
        self.assertEqual(self.m.log[0][1], {"sustained": 90, "short": 110})
        self.assertEqual(self.m.log[1][1], 10)
        self.assertEqual([c.setting for c in changes],
                         ["cpu_power_w", "gpu_ctgp_offset", "fan_curve_cpu", "fan_curve_gpu"])

    def test_what_holds_is_not_rewritten(self):
        self.apply(MINE)
        self.m.log.clear()
        self.assertEqual(self.apply(MINE), [])

    def test_unknown_limits_are_left_out(self):
        self.apply({"cpu_power_system": False,
                    "cpu_power_w": {"sustained": 60, "turbo": 999}})
        self.assertEqual(self.m.log, [("cpu", {"sustained": 60})])

    def test_drift_is_reported_against_what_the_hardware_holds(self):
        self.apply(MINE)
        self.m.gpu = 3
        self.assertEqual(self.hw.drift(MINE),
                         {"gpu_ctgp_offset": {"desired": 10, "actual": 3}})

    def test_a_limit_left_out_is_not_drift(self):
        self.m.cpu = {"sustained": 90, "short": 140}
        self.assertEqual(self.hw.drift({"cpu_power_system": False,
                                        "cpu_power_w": {"sustained": 90}}), {})

    def test_unreadable_limits_are_written_every_time_and_never_drift(self):
        m = self.pin(StubPower(readable=False))
        want = {"cpu_power_system": False, "cpu_power_w": {"sustained": 70}}
        self.apply(want)
        self.apply(want)
        self.assertEqual([e[0] for e in m.log], ["cpu", "cpu"])
        self.assertEqual(self.hw.drift(want), {})

    def test_a_refusal_is_a_failed_change(self):
        self.m.fail = "the EC did not take it"
        changes = self.apply({"gpu_power_system": False, "gpu_ctgp_offset": 10})
        self.assertEqual([(c.setting, c.ok) for c in changes],
                         [("gpu_ctgp_offset", False)])
        self.assertIn("did not take it", changes[0].error)

    def test_a_value_that_isnt_a_number_is_a_failed_change(self):
        changes = self.apply({"gpu_power_system": False, "gpu_ctgp_offset": "lots"})
        self.assertEqual([(c.setting, c.ok) for c in changes],
                         [("gpu_ctgp_offset", False)])
        changes = self.apply({"cpu_power_system": False, "cpu_power_w": 90})
        self.assertEqual([(c.setting, c.ok) for c in changes], [("cpu_power_w", False)])
        self.assertEqual(self.m.log, [])

    def test_dry_run_writes_nothing(self):
        changes = self.apply(MINE, dry_run=True)
        self.assertEqual(len(changes), 4)
        self.assertEqual(self.m.log, [])


class Release(Base):

    def test_switching_back_releases_once(self):
        self.apply(MINE)
        self.m.log.clear()
        changes = self.apply({"gpu_power_system": True}, previous=MINE)
        self.assertEqual(self.m.log, [("release gpu",)])
        self.assertEqual([(c.setting, c.was, c.now) for c in changes],
                         [("gpu_power_system", False, True)])
        self.assertIsNone(self.m.gpu)

    def test_each_group_releases_its_own(self):
        self.apply(SYSTEM, previous=MINE)
        self.assertEqual(self.m.log, [("release cpu",), ("release gpu",),
                                      ("release curves",)])

    def test_not_when_it_was_already_the_systems(self):
        self.apply({"gpu_power_system": True}, previous=SYSTEM)
        self.assertEqual(self.m.log, [])

    def test_not_when_the_request_is_about_something_else(self):
        self.apply({"native_mode": "even"}, previous=MINE)
        self.assertEqual(self.m.log, [])

    def test_not_without_the_profile_it_replaces(self):
        self.apply({"gpu_power_system": True})
        self.assertEqual(self.m.log, [])


class AfterTheMode(Base):

    def test_a_mode_change_writes_the_users_values_again(self):
        self.apply(MINE)
        self.m.log.clear()
        self.apply({"native_mode": "fast", **power.carried(MINE)})
        self.assertEqual([e[0] for e in self.m.log], ["mode", "cpu", "gpu", "curves"])

    def test_boost_goes_after_the_mode(self):
        self.apply({"native_mode": "fast", "fan_boost": True})
        self.assertEqual(self.m.log, [("mode", "fast"), ("boost", True)])
        self.assertTrue(self.m.boost)

    def test_boost_alone(self):
        self.apply({"fan_boost": True})
        self.assertEqual(self.m.log, [("boost", True)])
        self.assertEqual(self.apply({"fan_boost": True}), [])

    def test_boost_goes_before_the_groups(self):
        self.apply({"native_mode": "fast", "fan_boost": True, **MINE})
        self.assertEqual([e[0] for e in self.m.log],
                         ["mode", "boost", "cpu", "gpu", "curves"])

    def test_a_boost_change_writes_the_groups_again(self):
        self.apply(MINE)
        self.m.log.clear()
        self.apply({"fan_boost": True, **MINE})
        self.assertEqual([e[0] for e in self.m.log], ["boost", "cpu", "gpu", "curves"])
        self.m.log.clear()
        self.apply({"fan_boost": True, **MINE})        # no change: nothing
        self.assertEqual(self.m.log, [])

    def test_a_release_writes_the_groups_after_it_again(self):
        self.apply(MINE)
        self.m.log.clear()
        want = {**MINE, "cpu_power_system": True}
        self.apply(want, previous=MINE)
        self.assertEqual([e[0] for e in self.m.log],
                         ["release cpu", "gpu", "curves"])

    def test_a_failed_mode_doesnt_force_the_rest(self):
        self.apply(MINE)
        self.m.log.clear()
        self.m.fail = "no"
        changes = self.apply({"native_mode": "fast", **MINE})
        self.assertEqual([c.setting for c in changes], ["native_mode"])


class Curves(Base):

    def test_a_bad_curve_never_reaches_the_machine(self):
        bad = [list(p) for p in CURVE]
        bad[3][2] = 20                                  # below the point before
        changes = self.apply({**MINE, "fan_curve_gpu": bad})
        failed = [c for c in changes if not c.ok]
        self.assertEqual([c.setting for c in failed], ["fan_curve_cpu"])
        self.assertIn("nothing was written", failed[0].error)
        self.assertNotIn("curves", [e[0] for e in self.m.log])

    def test_every_fan_needs_a_curve(self):
        changes = self.apply({"fan_curve_system": False, "fan_curve_cpu": CURVE_L})
        self.assertFalse(changes[0].ok)
        self.assertIn("fan_curve_gpu", changes[0].error)
        self.assertEqual(self.m.log, [])

    def test_one_write_for_both(self):
        self.apply({"fan_curve_system": False, "fan_curve_cpu": CURVE_L,
                    "fan_curve_gpu": CURVE_L})
        (entry,) = self.m.log
        self.assertEqual(set(entry[1]), {"cpu", "gpu"})
        self.assertEqual(entry[1]["cpu"][1], FanPoint(45, 40, 30))


class Check(unittest.TestCase):
    SPEC = FanCurves(("cpu",), 3, 5, 25, 100)

    def ok(self, pts):
        return fans.check(pts, self.SPEC)

    def bad(self, pts, words):
        with self.assertRaises(fans.CurveError) as e:
            fans.check(pts, self.SPEC)
        self.assertIn(words, str(e.exception))

    def test_a_good_curve(self):
        self.assertEqual(self.ok([[0, 0, 0], [50, 45, 30], [80, 75, 100]])[2],
                         FanPoint(80, 75, 100))

    def test_the_off_band_first(self):
        self.ok([[55, 0, 0], [70, 60, 40], [85, 80, 100]])
        self.bad([[0, 0, 30], [50, 45, 0], [80, 75, 100]], "outside 25-100")
        self.bad([[0, 0, 10], [50, 45, 30], [80, 75, 100]], "neither off")

    def test_count(self):
        self.bad([[0, 0, 0], [50, 45, 30]], "takes 3-5")

    def test_rising_and_hysteresis(self):
        self.bad([[0, 0, 0], [50, 45, 30], [50, 45, 40]], "not above")
        self.bad([[0, 0, 0], [50, 50, 30], [80, 75, 40]], "below where it rises")
        self.bad([[0, 0, 0], [50, 45, 30], [101, 75, 40]], "outside 0-100")

    def test_hotter_is_never_slower(self):
        self.bad([[0, 0, 0], [50, 45, 60], [80, 75, 40]], "never be slower")

    def test_shape(self):
        self.bad("x", "takes")
        self.bad([[0, 0], [1, 0, 30], [2, 1, 30]], "expected [up")


class Status(Base):

    def test_power_status(self):
        st = power.status(self.m, {"gpu_power_system": False})
        self.assertTrue(st["cpu_power"]["system"])
        self.assertFalse(st["gpu_power"]["system"])
        self.assertEqual(st["gpu_power"]["spec"]["max_w"], 25)
        self.assertEqual(st["cpu_power"]["spec"]["limits"][0]["id"], "sustained")

    def test_power_status_without_them(self):
        st = power.status(NoModes(), {})
        self.assertFalse(st["cpu_power"]["supported"])
        self.assertIn("no cpu_power", st["cpu_power"]["why"])
        self.assertFalse(power.status(None, {})["gpu_power"]["supported"])

    def test_fan_status(self):
        st = fanstatus.fan_status(self.m, {"fan_curve_cpu": CURVE_L}, {"fan_curve_cpu": None})
        self.assertTrue(st["supported"] and st["system"])
        self.assertEqual(st["cpu"], CURVE_L)                 # the saved one, to edit
        self.assertEqual(st["presets"]["quiet"]["gpu"], CURVE_L)
        self.assertEqual(st["min_duty"], 25)

    def test_carried_leaves_the_systems_out(self):
        self.assertEqual(power.carried(SYSTEM), {})
        self.assertEqual(power.carried({"gpu_power_system": False, "gpu_ctgp_offset": 4}),
                         {"gpu_power_system": False, "gpu_ctgp_offset": 4})


class Shape(unittest.TestCase):

    def test_every_group_is_a_capability_with_its_switch(self):
        for g in GROUPS:
            self.assertEqual(hardware.FEATURE_KEYS[g.capability][0], g.switch)
            self.assertIn(g.release, CAPABILITY_METHODS[g.capability])

    def test_the_stub_is_a_well_formed_class(self):
        self.assertEqual(check_class(StubPower), [])


if __name__ == "__main__":
    unittest.main()


class Server(Base):
    """The daemon's side: a mode change keeps the user's groups, and a
    change of intent is applied against the profile it replaces."""

    def setUp(self):
        super().setUp()
        open_gate(self)
        self.saved = dict(MINE, fan_boost=True)
        from hydroc import server
        self.server = server
        for name, fn in (("load_profile", lambda *a, **k: (dict(self.saved), "test")),
                         ("save_profile", self._save)):
            p = mock.patch.object(server, name, side_effect=fn)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(server, "_hw", self.hw)
        p.start()
        self.addCleanup(p.stop)

    def _save(self, profile, *a, **k):
        self.saved = dict(profile)
        return "test"

    def test_a_mode_keeps_the_users_limits_and_boost(self):
        self.apply(MINE)
        self.m.log.clear()
        r = self.server.apply_native("quiet")
        self.assertTrue(r["ok"], r)
        self.assertEqual([e[0] for e in self.m.log],
                         ["mode", "boost", "cpu", "gpu", "curves"])
        self.assertEqual(self.saved["native_mode"], "quiet")

    def test_nothing_rides_along_that_is_the_systems(self):
        self.saved = dict(SYSTEM)
        self.server.apply_native("quiet")
        self.assertEqual(self.m.log, [("mode", "quiet")])

    def post_apply(self, payload):
        import json
        import threading
        import urllib.request
        from http.server import ThreadingHTTPServer
        srv = ThreadingHTTPServer(("127.0.0.1", 0), self.server.Handler)
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        req = urllib.request.Request(
            f"http://127.0.0.1:{srv.server_address[1]}/api/apply",
            data=json.dumps(payload).encode(), method="POST",
            headers={"Content-Type": "application/json",
                     self.server.apitoken.HEADER: self.server._tokens.token})
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read())

    def test_switching_back_through_the_api_releases(self):
        self.apply(MINE)
        self.m.log.clear()
        r = self.post_apply({"settings": {"gpu_power_system": True}, "persist": True})
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.m.log, [("release gpu",)])
        self.assertTrue(self.saved["gpu_power_system"])
        self.assertEqual(self.saved["gpu_ctgp_offset"], 10)     # kept for next time

    def test_reapply_releases_nothing(self):
        self.saved = dict(SYSTEM)
        self.m.gpu = 20                                         # another tool's
        self.post_apply({"persist": False})
        self.assertEqual(self.m.gpu, 20)
