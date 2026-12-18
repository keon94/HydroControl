# SPDX-License-Identifier: MIT
"""vendors/brands/eluktronics/hydroc16/g1.py on the G1's own data from
config/, over EC RAM in memory and a driver sysfs in a temporary directory.

No G1 is left to run this on (config/ marks it untested); what's pinned here
is the old G1 code's order of writes, on today's parts.
"""

import os
import tempfile
import unittest
from unittest import mock

from tests.machines.fake_machine import G1_KEY
from tests.machines.test_ec import _Memory
from vendors import loader
from vendors.brands.eluktronics.hydroc16.g1 import G1
from vendors.chassis.uniwill.driver import PLATFORM, Driver
from vendors.models import FanPoint, VariantData
from vendors.protocols import MachineError

MODE, LATCH, AP_OEM, PL1, PL2, PL4, TCC = 0x0751, 0x0727, 0x0741, 0x0783, 0x0784, 0x0785, 0x0786
UNIVERSAL, ENABLE, CPU_UP = 0x07C5, 0x07C6, 0x0F00
ARMED, DOUBLE_PL4, BOOST = 0x40, 0x80, 0x40
QUIET = tuple(FanPoint(*p) for p in ((0, 0, 30), (55, 53, 40), (79, 77, 60), (95, 93, 100)))


class G1Test(unittest.TestCase):

    def setUp(self):
        p = mock.patch("time.sleep")
        p.start()
        self.addCleanup(p.stop)
        config = loader.load()
        v = config.variants[G1_KEY]
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.mem = _Memory(frozenset())
        self.mem.ram.update({AP_OEM: 0x01, MODE: 0x00})
        self.applied = None
        chassis = config.chassis[v.chassis]
        data = VariantData(key=v.key, name=v.name, chassis=chassis,
                           data=loader.flatten(v.data),
                           driver=Driver(chassis["driver"], root=self.root))
        self.g1 = G1(data, transport=self.mem, variables=mock.Mock(),
                     applied_tcc=lambda: self.applied)

    def writes_to(self, *addrs):
        return [(a, v) for a, v in self.mem.writes if a in addrs]


class Modes(G1Test):

    def test_capabilities(self):
        for cap in ("modes", "fan_boost", "fan_curve", "cpu_power", "cpu_temp_limit",
                    "gpu_power", "gpu_mode"):
            self.assertTrue(self.g1.supports(cap), cap)

    def test_the_modes_tables_go_in_then_the_mode_then_the_switches_clear(self):
        self.g1.apply_mode("office")
        addrs = [a for a, _ in self.mem.writes]
        last_table = max(i for i, a in enumerate(addrs) if a >= CPU_UP)
        self.assertLess(last_table, addrs.index(MODE))
        self.assertEqual(self.mem.ram[MODE], 0xA0)
        self.assertEqual(self.mem.ram[CPU_UP + 1], 57)           # office's own, kept
        self.assertEqual(self.mem.ram[ENABLE] & 0x04, 0)          # the firmware's fans
        self.assertEqual(self.g1.current_mode(), "office")

    def test_the_users_curves_go_back_over_the_modes(self):
        self.g1.set_fan_curves({"cpu": QUIET, "gpu": QUIET})
        self.g1.apply_mode("beast")
        self.assertEqual(self.mem.ram[MODE], 0x10)
        self.assertEqual(self.g1.current_fan_curves(), {"cpu": QUIET, "gpu": QUIET})

    def test_the_cpus_limits_are_handed_back_before_the_mode(self):
        self.g1.set_cpu_power({"sustained": 90})
        self.mem.writes.clear()
        self.g1.apply_mode("balanced")
        order = [a for a, _ in self.writes_to(PL1, LATCH, MODE)]
        self.assertEqual(order, [PL1, LATCH, MODE])
        self.assertEqual((self.mem.ram[PL1], self.mem.ram[LATCH] & ARMED), (0, 0))

    def test_an_unknown_mode_writes_nothing(self):
        with self.assertRaises(MachineError):
            self.g1.apply_mode("turbo")
        self.assertEqual(self.mem.writes, [])

    def test_boost_doesnt_hide_the_mode(self):
        self.mem.ram[MODE] = 0x10 | BOOST
        self.assertEqual(self.g1.current_mode(), "beast")
        self.assertTrue(self.g1.fan_boost())


class CpuPower(G1Test):

    def test_the_latch_is_set_fresh_then_the_watts(self):
        self.mem.ram[LATCH] = ARMED
        self.g1.set_cpu_power({"sustained": 90, "short": 110})
        self.assertEqual(self.mem.writes, [(LATCH, 0x00), (LATCH, ARMED), (PL1, 90), (PL2, 110)])
        self.assertEqual(self.g1.current_cpu_power(), {"sustained": 90, "short": 110})

    def test_pl4_at_half_scale_goes_in_steps_of_two(self):
        self.mem.ram[LATCH] = DOUBLE_PL4
        steps = {lim.id: lim.step_w for lim in self.g1.cpu_power().limits}
        self.assertEqual(steps, {"sustained": 1, "short": 1, "peak": 2})
        self.g1.set_cpu_power({"peak": 200})
        self.assertEqual(self.mem.ram[PL4], 100)
        self.assertEqual(self.g1.current_cpu_power(), {"peak": 200})
        with self.assertRaises(MachineError):
            self.g1.set_cpu_power({"peak": 201})

    def test_refused_before_anything_is_written(self):
        for watts in ({"sustained": 14}, {"peak": 251}, {"turbo": 50},
                      {"sustained": 100, "short": 90}):
            with self.subTest(watts=watts), self.assertRaises(MachineError):
                self.g1.set_cpu_power(watts)
        self.assertEqual(self.mem.writes, [])

    def test_without_manual_control_nothing_is_written(self):
        self.mem.ram[AP_OEM] = 0x00
        with self.assertRaises(MachineError):
            self.g1.set_cpu_power({"sustained": 90})
        self.assertEqual(self.mem.writes, [])

    def test_released_zeroed_unlatched_and_the_mode_written_again(self):
        self.mem.ram[MODE] = 0x10 | BOOST
        self.g1.set_cpu_power({"sustained": 90})
        self.mem.writes.clear()
        self.g1.release_cpu_power()
        self.assertEqual(self.mem.writes, [(PL1, 0), (LATCH, 0x00), (MODE, 0x10 | BOOST)])
        self.assertIsNone(self.g1.current_cpu_power())


class TempLimit(G1Test):

    def test_set_and_read_back(self):
        self.g1.set_cpu_temp_limit(20)
        self.assertEqual(self.mem.ram[TCC], 0x80 | 20)
        self.assertEqual(self.g1.current_cpu_temp_limit(), 20)
        self.assertEqual(self.g1.cpu_temp_limit().label, "Throttle offset")

    def test_the_cpus_own_offset_is_what_reads(self):
        self.mem.ram[TCC] = 0x80 | 20
        self.applied = 0
        self.assertEqual(self.g1.current_cpu_temp_limit(), 0)

    def test_a_byte_the_cpu_lost_is_sent_again(self):
        self.mem.ram[TCC] = 0x80 | 20
        self.applied = 0
        self.g1.set_cpu_temp_limit(20)
        self.assertEqual(self.writes_to(TCC), [(TCC, 0), (TCC, 0x80 | 20)])

    def test_released_to_the_firmware(self):
        self.g1.set_cpu_temp_limit(20)
        self.g1.release_cpu_temp_limit()
        self.assertEqual(self.mem.ram[TCC], 0)
        self.assertIsNone(self.g1.current_cpu_temp_limit())

    def test_out_of_range(self):
        for c in (0, 64):
            with self.subTest(c=c), self.assertRaises(MachineError):
                self.g1.set_cpu_temp_limit(c)
        self.assertEqual(self.mem.writes, [])


class GpuPower(G1Test):

    def bind(self, offset="0"):
        platform = os.path.join(self.root, PLATFORM)
        os.makedirs(platform)
        with open(os.path.join(platform, "ctgp_offset"), "w") as fh:
            fh.write(offset + "\n")
        os.symlink("/dev/null", os.path.join(platform, "driver"))
        return os.path.join(platform, "ctgp_offset")

    def test_through_the_drivers_file(self):
        path = self.bind()
        self.assertIsNone(self.g1.current_gpu_power())
        self.g1.set_gpu_power(15)
        with open(path) as fh:
            self.assertEqual(fh.read(), "15")
        self.assertEqual(self.g1.current_gpu_power(), 15)
        self.g1.release_gpu_power()
        self.assertIsNone(self.g1.current_gpu_power())

    def test_the_range_is_config(self):
        self.bind()
        spec = self.g1.gpu_power()
        self.assertEqual((spec.min_w, spec.max_w, spec.base_w), (0, 25, None))
        with self.assertRaises(MachineError):
            self.g1.set_gpu_power(26)

    def test_without_the_driver(self):
        self.assertIsNone(self.g1.current_gpu_power())
        with self.assertRaises(MachineError):
            self.g1.set_gpu_power(10)


if __name__ == "__main__":
    unittest.main()
