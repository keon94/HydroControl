# SPDX-License-Identifier: MIT
"""The G2's fan curves (vendors/chassis/uniwill/fantables.py through g2.py),
against the fake G2: the measured sequence of 2026-12-16
(tmp/g2_fancurve2_test.py --latch), and the latch it shares with the GPU's
power.
"""

import time
import unittest
from unittest import mock

from hydroc.fans import curves as fans
from tests.machines.fake_machine import FakeMachine
from vendors import loader
from vendors.models import FanPoint
from vendors.protocols import MachineError

LATCH, CONTROL = 0x0727, 0x0743
UNIVERSAL, ENABLE = 0x07C5, 0x07C6
TABLE = {"cpu": 0x0F00, "gpu": 0x0F30}            # up; down +0x10, duty +0x20
QUIET = ((0, 0, 30), (31, 29, 30), (55, 53, 40), (79, 77, 60), (95, 93, 100))


def curves(pts=QUIET):
    c = tuple(FanPoint(*p) for p in pts)
    return {"cpu": c, "gpu": c}


class G2FansTest(unittest.TestCase):

    def setUp(self):
        p = mock.patch.object(time, "sleep")
        p.start()
        self.addCleanup(p.stop)

    def g2(self, **kw):
        regs = {UNIVERSAL: 0x60, ENABLE: 0x00, **kw.pop("regs", {})}
        self.m = FakeMachine(regs=regs, **kw).start()
        self.addCleanup(self.m.stop)
        d = loader.detect()
        self.assertIsNotNone(d.machine, d.why + (d.error or ""))
        return d.machine

    def table(self, fan, part):
        base = TABLE[fan] + {"up": 0, "down": 0x10, "duty": 0x20}[part]
        return [self.m.regs.get(base + i, 0) for i in range(16)]

    def first(self, pred):
        return next(i for i, w in enumerate(self.m.ec_writes) if pred(w))


class Spec(G2FansTest):

    def test_the_capability_comes_from_config(self):
        g = self.g2()
        self.assertEqual(g.source("fan_curve"), "config")
        s = g.fan_curves()
        self.assertEqual(s.fans, ("cpu", "gpu"))
        self.assertEqual((s.min_duty, s.max_points, s.max_temp_c), (25, 11, 100))
        self.assertIn("EC's own temperatures", s.note)

    def test_every_preset_passes_the_engines_check_and_never_stops_a_fan(self):
        s = self.g2().fan_curves()
        self.assertEqual(sorted(s.presets), ["cool", "quiet"])
        for name, by_fan in s.presets.items():
            for fan, pts in by_fan.items():
                with self.subTest(preset=name, fan=fan):
                    fans.check(fans.as_lists(pts), s, fan)
                    self.assertGreaterEqual(min(p.duty for p in pts), s.min_duty)

    def test_the_firmwares_until_taken(self):
        g = self.g2()
        self.assertIsNone(g.current_fan_curves())
        self.assertEqual(self.m.ec_writes, [])


class Put(G2FansTest):

    def test_the_measured_order(self):
        g = self.g2()
        g.set_fan_curves(curves())
        w = self.m.ec_writes
        latch = self.first(lambda x: x[0] == LATCH)
        cpu = self.first(lambda x: 0x0F00 <= x[0] < 0x0F30)
        gpu = self.first(lambda x: 0x0F30 <= x[0] < 0x0F60)
        uni = self.first(lambda x: x[0] == UNIVERSAL)
        self.assertEqual(w[latch], (LATCH, 0x40))
        self.assertLess(latch, cpu)
        self.assertLess(cpu, gpu)
        self.assertLess(gpu, uni)
        self.assertEqual(w[uni], (UNIVERSAL, 0xC0))          # ((0x60|0x80)&~0x20)|0x40
        self.assertEqual(w[uni + 1:], [(ENABLE, 0x00), (ENABLE, 0x04)])

    def test_the_bytes(self):
        self.g2().set_fan_curves(curves())
        for fan in TABLE:
            self.assertEqual(self.table(fan, "up"), [0, 31, 55, 79, 95] + [0xFF] * 11)
            self.assertEqual(self.table(fan, "down"), [0, 29, 53, 77, 93] + [0xFF] * 11)
            self.assertEqual(self.table(fan, "duty"), [60, 60, 80, 120, 200] + [200] * 11)

    def test_reads_back_as_written(self):
        g = self.g2()
        g.set_fan_curves(curves())
        self.assertEqual(g.current_fan_curves(), curves())
        self.assertEqual(self.m.regs[UNIVERSAL], 0xE0)       # bit 5, the EC's own

    def test_a_set_latch_is_not_written_again(self):
        g = self.g2(regs={LATCH: 0x42})
        g.set_fan_curves(curves())
        self.assertNotIn(LATCH, [a for a, _ in self.m.ec_writes])

    def test_below_the_floor_or_too_many_points_writes_nothing(self):
        for pts in (((0, 0, 0), (40, 38, 30), (60, 58, 50)),
                    ((0, 0, 30), (40, 38, 20), (60, 58, 50)),
                    tuple((i * 8, i * 8 - 2 if i else 0, 50) for i in range(12))):
            with self.subTest(n=len(pts)):
                g = self.g2()
                with self.assertRaises(MachineError):
                    g.set_fan_curves(curves(pts))
                self.assertEqual(self.m.ec_writes, [])
                self.m.stop()

    def test_refused_without_the_drivers_manual_control(self):
        g = self.g2(regs={0x0741: 0x00})
        with self.assertRaises(MachineError):
            g.set_fan_curves(curves())
        self.assertEqual(self.m.ec_writes, [])


class Release(G2FansTest):

    def test_backwards_latch_last(self):
        g = self.g2(regs={LATCH: 0x02})
        g.set_fan_curves(curves())
        self.m.ec_writes.clear()
        g.release_fan_curves()
        w = self.m.ec_writes
        self.assertEqual(w[:2], [(ENABLE, 0x00), (UNIVERSAL, 0x60)])
        self.assertEqual(w[-1], (LATCH, 0x02))
        for fan in TABLE:
            for part in ("up", "down", "duty"):
                self.assertEqual(self.table(fan, part), [0] * 16, (fan, part))
        self.assertIsNone(g.current_fan_curves())

    def test_the_gpus_power_keeps_the_latch(self):
        g = self.g2()
        g.set_gpu_power(10)
        g.set_fan_curves(curves())
        g.release_fan_curves()
        self.assertEqual(self.m.regs[LATCH], 0x40)
        self.assertEqual(g.current_gpu_power(), 10)

    def test_the_fans_keep_the_latch_from_the_gpus_release(self):
        """Without it the GPU fan stopped under the tables."""
        g = self.g2()
        g.set_gpu_power(10)
        g.set_fan_curves(curves())
        g.release_gpu_power()
        self.assertEqual(self.m.regs[LATCH], 0x40)
        self.assertEqual(self.m.regs[CONTROL], 0)
        self.assertEqual(g.current_fan_curves(), curves())


if __name__ == "__main__":
    unittest.main()


COOL = ((0, 0, 40), (31, 29, 45), (55, 53, 55), (79, 77, 80), (95, 93, 100))


class Kept(G2FansTest):
    """Reading both tables is ~100 EC accesses; every page asks. What was
    last read or written is kept, and checked with five."""

    def reads(self, fn):
        from vendors.chassis.uniwill import ec as ec_mod
        real = ec_mod.Transport.read
        n = [0]

        def count(transport, addr):
            n[0] += 1
            return real(transport, addr)
        with mock.patch.object(ec_mod.Transport, "read", count):
            out = fn()
        return out, n[0]

    def test_after_a_write_a_read_is_five_accesses(self):
        g = self.g2()
        g.set_fan_curves(curves())
        got, n = self.reads(g.current_fan_curves)
        self.assertEqual(got, curves())
        self.assertEqual(n, 5)

    def test_tables_found_in_force_are_read_once(self):
        g = self.g2()
        g.set_fan_curves(curves())
        g.fans._known = None                   # as a fresh server finds them
        got, first = self.reads(g.current_fan_curves)
        self.assertEqual(got, curves())
        self.assertGreater(first, 90)
        self.assertEqual(self.reads(g.current_fan_curves)[1], 5)

    def test_a_table_the_ec_lost_is_read_again(self):
        g = self.g2()
        g.set_fan_curves(curves())
        self.m.regs[TABLE["gpu"] + 0x20] = 0       # its first duty byte, zeroed
        got = g.current_fan_curves()
        self.assertNotEqual(got["gpu"], curves()["gpu"])
        self.assertEqual(got["cpu"], curves()["cpu"])

    def test_released_nothing_is_kept(self):
        g = self.g2()
        g.set_fan_curves(curves())
        g.release_fan_curves()
        self.assertIsNone(g.current_fan_curves())
        self.assertIsNone(g.fans._known)

    def test_a_read_a_write_overtook_is_not_kept(self):
        """The server reads on other threads while an apply writes. A
        reading begun before a write and finished after it holds the old
        curves; kept, it would outlive the write."""
        g = self.g2()
        g.set_fan_curves(curves())
        g.fans._known = None
        real = g.fans._decode
        done = []

        # Starts where QUIET does, so the first duty bytes can't tell them apart.
        same_start = (QUIET[0], (40, 38, 50), (60, 58, 70), (95, 93, 100))

        def decode_then_write(fan):
            old = real(fan)
            if not done:
                done.append(1)
                g.set_fan_curves(curves(same_start))   # lands mid-read
            return old
        with mock.patch.object(g.fans, "_decode", decode_then_write):
            g.fans.current()
        self.assertEqual(g.current_fan_curves(), curves(same_start))

    def test_a_failed_write_keeps_nothing(self):
        g = self.g2()
        g.set_fan_curves(curves())
        with mock.patch.object(g.fans.ec, "write_table", side_effect=OSError("EC")):
            with self.assertRaises(Exception):
                g.set_fan_curves(curves(COOL))
        self.assertIsNone(g.fans._known)
