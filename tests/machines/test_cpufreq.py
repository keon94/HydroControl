# SPDX-License-Identifier: MIT
"""The CPU's frequency range through cpufreq (vendors/generic/cpufreq.py),
against a stand-in sysfs tree, and the kernel tier that offers it to every
machine (vendors/protocols.py)."""

import os
import tempfile
import unittest

from tests.machines.fake_cpufreq import make_policies, read_policy
from vendors.generic.cpufreq import CpuFreq
from vendors.models import CpuFreqRange, VariantData
from vendors.protocols import MachineError, MachineProtocol, Unsupported


class CpuFreqTest(unittest.TestCase):

    def setUp(self):
        self.root = tempfile.mkdtemp()
        # Two kinds of core: one tops out at 5.46 GHz, the other at 4.8.
        make_policies(self.root, [(1217106, 5460527), (1217106, 5460527),
                                  (1400000, 4800000)])
        self.f = CpuFreq(root=self.root)

    def test_the_range_spans_every_core(self):
        self.assertTrue(self.f.offers("cpu_freq"))
        self.assertFalse(self.f.offers("cpu_power"))
        self.assertEqual(self.f.cpu_freq(), CpuFreqRange(1217, 5461))

    def test_in_force_is_the_widest_any_core_is_held_to(self):
        self.assertEqual(self.f.current_cpu_freq(), {"min": 1217, "max": 5461})

    def test_set_holds_every_policy(self):
        self.f.set_cpu_freq({"min": 2000, "max": 4000})
        for n in range(3):
            self.assertEqual(read_policy(self.root, n)[2:], (2000000, 4000000))
        self.assertEqual(self.f.current_cpu_freq(), {"min": 2000, "max": 4000})

    def test_a_ceiling_a_core_can_t_reach_is_clamped_and_still_holds(self):
        self.f.set_cpu_freq({"min": 1217, "max": 5000})
        self.assertEqual(read_policy(self.root, 2)[3], 4800000)
        self.assertEqual(self.f.current_cpu_freq()["max"], 5000)

    def test_a_floor_above_the_old_ceiling_gets_there(self):
        self.f.set_cpu_freq({"min": 1500, "max": 2000})
        self.f.set_cpu_freq({"min": 3000, "max": 4000})
        self.assertEqual(self.f.current_cpu_freq(), {"min": 3000, "max": 4000})

    def test_out_of_range_or_upside_down_writes_nothing(self):
        for bad in ({"min": 1000, "max": 4000}, {"min": 2000, "max": 6000},
                    {"min": 4000, "max": 3000}, {"max": 3000}, {"min": "x", "max": 1}):
            with self.assertRaises(MachineError):
                self.f.set_cpu_freq(bad)
        self.assertEqual(self.f.current_cpu_freq(), {"min": 1217, "max": 5461})

    def test_release_gives_each_core_its_whole_range(self):
        self.f.set_cpu_freq({"min": 2000, "max": 3000})
        self.f.release_cpu_freq()
        self.assertEqual(read_policy(self.root, 0)[2:], (1217106, 5460527))
        self.assertEqual(read_policy(self.root, 2)[2:], (1400000, 4800000))

    def test_a_refused_write_says_where(self):
        path = os.path.join(self.root, "sys/devices/system/cpu/cpufreq/policy1/scaling_max_freq")
        os.chmod(path, 0o444)
        if os.access(path, os.W_OK):
            self.skipTest("running as root")
        with self.assertRaises(MachineError) as cm:
            self.f.set_cpu_freq({"min": 2000, "max": 3000})
        self.assertIn("policy1/scaling_max_freq", str(cm.exception))

    def test_no_cpufreq_offers_nothing(self):
        f = CpuFreq(root=tempfile.mkdtemp())
        self.assertFalse(f.offers("cpu_freq"))
        self.assertIsNone(f.current_cpu_freq())
        with self.assertRaises(Unsupported):
            f.cpu_freq()


class _Machine(MachineProtocol):
    pass


class KernelTier(unittest.TestCase):
    """After the class and the driver, Linux itself."""

    def _machine(self, root):
        return _Machine(VariantData("a/b/c", "Probe", {}, {},
                                    kernel=(CpuFreq(root=root),)))

    def test_a_machine_gets_the_range_from_the_kernel(self):
        root = tempfile.mkdtemp()
        make_policies(root, [(1200000, 5000000)])
        m = self._machine(root)
        self.assertEqual(m.source("cpu_freq"), "kernel")
        self.assertEqual(m.cpu_freq(), CpuFreqRange(1200, 5000))
        m.set_cpu_freq({"min": 1200, "max": 3000})
        self.assertEqual(m.current_cpu_freq(), {"min": 1200, "max": 3000})

    def test_without_cpufreq_it_says_why(self):
        m = self._machine(tempfile.mkdtemp())
        self.assertIsNone(m.source("cpu_freq"))
        self.assertIn("no cpufreq driver", m.unavailable("cpu_freq"))
        with self.assertRaises(Unsupported):
            m.cpu_freq()

    def test_the_kernel_offers_only_its_own(self):
        root = tempfile.mkdtemp()
        make_policies(root, [(1200000, 5000000)])
        self.assertIsNone(self._machine(root).source("cpu_power"))


if __name__ == "__main__":
    unittest.main()
