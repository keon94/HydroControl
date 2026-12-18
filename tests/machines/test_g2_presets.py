# SPDX-License-Identifier: MIT
"""Presets on a G2, faked at the operating system's edge: its three modes
are the built-in presets, and a preset of the user's puts its mode, CPU and
GPU power in force; a built-in one afterwards hands them back."""

import unittest
from types import SimpleNamespace
from unittest import mock

from hydroc.core import hardware, machine
from hydroc.performance import presets
from hydroc.server.daemon import Daemon
from tests.engine.daemon_stub import Gate
from tests.machines.fake_machine import FakeMachine

CTGP = 0x0744                      # the cTGP offset


class G2Presets(unittest.TestCase):

    def setUp(self):
        machine.pin(None)
        self.addCleanup(machine.pin, machine.UNIDENTIFIED)
        self.fake = FakeMachine(driver=True).start()
        self.addCleanup(self.fake.stop)
        self.m = machine.get()
        self.profile: dict = {}
        saved = SimpleNamespace(load=lambda: (dict(self.profile), None), save=self._save,
                                update=lambda change: self._save(change(dict(self.profile))),
                                adopt_legacy=lambda: False, where="p")
        self.d = Daemon(hw=hardware.Hardware(), profiles=saved, gate=Gate())
        p = mock.patch.object(hardware.gpumode, "status", return_value={})
        p.start()
        self.addCleanup(p.stop)

    def _save(self, prof):
        self.profile = dict(prof)
        return "p"

    def test_the_modes_are_the_built_in_presets(self):
        self.assertEqual([p["id"] for p in presets.describe(self.m, {})],
                         ["beast", "balanced", "office"])

    def test_each_has_its_own_icon(self):
        self.assertEqual([p["name"] for p in presets.describe(self.m, {})],
                         ["🚀 Beast", "⚖️ Balanced", "🍃 Office"])

    def test_a_users_preset_then_a_built_in_one(self):
        cpu = {lim.id: lim.min_w + 10 for lim in self.m.cpu_power().limits}
        self.profile, p = presets.save(self.m, {}, "Quiet gaming", "office", cpu, 10)
        out = self.d.presets.apply(p.id)
        self.assertTrue(out["ok"], out["changes"])
        self.assertEqual(out["applied"], p.id)
        self.assertEqual(out["state"]["native_mode"], "office")
        self.assertEqual(out["state"]["gpu_ctgp_offset"], 10)
        self.assertIn((CTGP, 10), self.fake.ec_writes)
        self.assertTrue(self.fake.smu_sends, "no CPU limit reached the SMU")

        out = self.d.presets.apply("balanced")
        self.assertTrue(out["ok"], out["changes"])
        self.assertEqual(out["applied"], "balanced")
        self.assertEqual(self.fake.ec_writes[-3:-1], [(CTGP, 0), (0x0743, 0)],
                         "the GPU offset wasn't handed back")
        self.assertEqual(out["state"]["native_mode"], "balanced")
        self.assertIsNone(out["state"]["gpu_ctgp_offset"])


if __name__ == "__main__":
    unittest.main()
