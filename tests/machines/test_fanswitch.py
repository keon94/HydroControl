# SPDX-License-Identifier: MIT
"""FanTables on the G1's way (vendors/chassis/uniwill/fanswitch.py, plain):
no latch, split then custom, and released with the tables kept. On the G1's
own registers from config/, over EC RAM in memory.
"""

import unittest

from tests.machines.fake_machine import G1_KEY
from tests.machines.test_ec import _Memory
from vendors import loader
from vendors.chassis.uniwill import ec as ec_mod
from vendors.chassis.uniwill.fanswitch import PlainSwitch
from vendors.chassis.uniwill.fantables import FanTableError, FanTables
from vendors.chassis.uniwill.models import FanTableConfig
from vendors.models import FanPoint

UNIVERSAL, ENABLE, CPU_UP, GPU_DUTY = 0x07C5, 0x07C6, 0x0F00, 0x0F50
QUIET = tuple(FanPoint(*p) for p in ((0, 0, 30), (55, 53, 40), (79, 77, 60), (95, 93, 100)))


class PlainTest(unittest.TestCase):

    def setUp(self):
        v = loader.flatten(loader.load().variants[G1_KEY].data)
        self.config = FanTableConfig.from_data(v["fan_curve"])
        self.mem = _Memory(frozenset())
        self.mem.ram.update({UNIVERSAL: 0x01, ENABLE: 0x10})   # bits not theirs
        self.tables = FanTables(ec_mod.EC({}, v["registers"], self.mem), self.config,
                                sleep=lambda _s: None)

    def test_the_g1_has_no_latch_and_the_plain_switch(self):
        self.assertIsNone(self.config.latch_register)
        self.assertIsInstance(self.tables.switch, PlainSwitch)
        self.assertTrue(self.tables.latched())

    def test_tables_then_split_then_custom(self):
        self.tables.put({"cpu": QUIET, "gpu": QUIET})
        addrs = [a for a, _ in self.mem.writes]
        last_table = max(i for i, a in enumerate(addrs) if a >= CPU_UP)
        self.assertEqual(addrs[last_table + 1:], [UNIVERSAL, ENABLE])
        self.assertEqual((self.mem.ram[UNIVERSAL], self.mem.ram[ENABLE]), (0x81, 0x14))
        self.assertEqual(self.tables.current(), {"cpu": QUIET, "gpu": QUIET})

    def test_released_the_switches_clear_and_the_tables_stay(self):
        self.tables.put({"cpu": QUIET, "gpu": QUIET})
        tables = {a: v for a, v in self.mem.ram.items() if a >= CPU_UP}
        self.mem.writes.clear()
        self.tables.release(keep_latch=False)
        self.assertEqual(self.mem.writes, [(ENABLE, 0x10), (UNIVERSAL, 0x01)])
        self.assertEqual({a: v for a, v in self.mem.ram.items() if a >= CPU_UP}, tables)
        self.assertIsNone(self.tables.current())

    def test_a_modes_own_tables_go_in_slot_for_slot(self):
        office = self.config.mode_tables["office"]
        self.tables.put_stock(office)
        self.assertEqual(self.mem.ram[CPU_UP + 8], 255)          # an unused slot, as read
        self.assertEqual(self.mem.ram[GPU_DUTY + 15], 110)       # 55 % of 200
        self.assertTrue(self.tables.in_force())

    def test_a_short_stock_table_writes_nothing(self):
        with self.assertRaises(FanTableError):
            self.tables.put_stock({"cpu": QUIET, "gpu": QUIET})
        self.assertEqual(self.mem.writes, [])


if __name__ == "__main__":
    unittest.main()
