# SPDX-License-Identifier: MIT
"""The fan curves can take a second or more to read and several to write.
No request waits on either: while one is under way the curves are left
out of what's read, /api/fan says which, and /api/telemetry's fan_seq
moves so an open window asks again when there's something new."""

import unittest
from unittest import mock

from engine.core import hardware, machine
from engine.core.events import Hub
from engine.core.hardware import Hardware
from engine.fans import status as fanstatus
from engine.fans.state import READING, WRITING, FanState
from tests.engine.stub_machine import CURVE, StubPower, detected

CURVE_L = [list(p) for p in CURVE]
MINE = {"fan_curve_system": False, "fan_curve_cpu": CURVE_L, "fan_curve_gpu": CURVE_L}


class Phases(unittest.TestCase):

    def test_readable_until_watched(self):
        """The CLI and the tests read straight away: no hub, no wait."""
        self.assertIsNone(FanState().phase)

    def test_reading_from_watch_until_the_hub_has_read(self):
        st, hub, seen = FanState(), Hub(), []
        st.watch(hub, lambda: seen.append(st.phase))
        self.assertEqual(st.phase, READING)
        for fn in hub._started:
            fn()
        self.assertEqual(seen, [READING])
        self.assertIsNone(st.phase)

    def test_waking_reads_again(self):
        st, hub, seen = FanState(), Hub(), []
        st.watch(hub, lambda: seen.append(st.phase))
        for fn in hub._started + hub._woke:
            fn()
        self.assertEqual(seen, [READING, READING])
        self.assertIsNone(st.phase)

    def test_a_read_that_fails_ends_too(self):
        st, hub = FanState(), Hub()
        st.watch(hub, mock.Mock(side_effect=OSError("EC")))
        with self.assertLogs("openchassis.fans", "WARNING"):
            hub._started[0]()
        self.assertIsNone(st.phase)

    def test_writing_outranks_reading_and_moves_seq(self):
        st = FanState()
        st._move(reads=1)
        before = st.seq
        with st.writing():
            self.assertEqual(st.phase, WRITING)
        self.assertEqual(st.phase, READING)
        self.assertEqual(st.seq, before + 2)


class Engine(unittest.TestCase):

    def setUp(self):
        p = mock.patch.object(hardware.gpumode, "status", return_value={})
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(machine.pin, machine.UNIDENTIFIED)
        self.m = StubPower()
        machine.pin(detected(self.m))
        self.hw = Hardware()

    def test_busy_curves_are_left_out_unread(self):
        self.m.current_fan_curves = mock.Mock(return_value=None)
        with self.hw.fan_state.writing():
            st = self.hw.read_state()
        self.assertNotIn("fan_curve_cpu", st)
        self.m.current_fan_curves.assert_not_called()

    def test_left_out_is_not_drift(self):
        with self.hw.fan_state.writing():
            self.assertEqual(self.hw.drift(MINE), {})

    def test_the_curves_are_written_inside_the_guard(self):
        seen = []
        real = self.m.set_fan_curves
        self.m.set_fan_curves = lambda c: (seen.append(self.hw.fan_state.phase), real(c))
        self.hw.apply(MINE)
        self.assertEqual(seen, [WRITING])
        self.assertIsNone(self.hw.fan_state.phase)

    def test_and_released_inside_it(self):
        self.hw.apply(MINE)
        seen = []
        self.m.release_fan_curves = lambda: seen.append(self.hw.fan_state.phase)
        self.hw.apply({**MINE, "fan_curve_system": True}, previous=MINE)
        self.assertEqual(seen, [WRITING])

    def test_other_groups_are_not(self):
        seen = []
        self.m.set_gpu_power = lambda v: seen.append(self.hw.fan_state.phase)
        self.hw.apply({"gpu_power_system": False, "gpu_ctgp_offset": 10})
        self.assertEqual(seen, [None])

    def test_fan_status_says_busy_and_names_no_profile(self):
        st = fanstatus.fan_status(self.m, MINE, {}, busy=READING)
        self.assertEqual(st["busy"], READING)
        self.assertIsNone(st["active_profile"])
        self.assertEqual(st["cpu"], CURVE_L)               # the saved one, to edit
        self.assertIsNone(fanstatus.fan_status(self.m, MINE, {})["busy"])


if __name__ == "__main__":
    unittest.main()
