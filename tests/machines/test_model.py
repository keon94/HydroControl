# SPDX-License-Identifier: MIT
"""G1 or G2 -- and nothing written to an EC whose map is not verified.

The DMI strings below are copied from the machines: the G1 as Prema Mod and
the factory left it, the G2 as it ships ("Eluktronics Inc.", a board name
with no generation in it).
"""

import dataclasses
import os
import tempfile
import unittest
from unittest import mock

from hydroc import model
from hydroc.ec import EC, ECWriteRejected

G1_DMI = {"sys_vendor": "ELUKTRONICS",
          "board_name": "HYDROC-16 powered by premamod.com",
          "product_name": "HYDROC-16", "product_sku": "HYDROC-16 G1"}
G2_DMI = {"sys_vendor": "Eluktronics Inc.", "board_name": "HYDROC-16",
          "product_name": "HYDROC-16 G2", "product_sku": "HYDROC-16 G2"}
MECH_DMI = {"sys_vendor": "ELUKTRONICS", "board_name": "MECH-15 G3R",
            "product_name": "MECH-15 G3R", "product_sku": "MECH-15 G3R"}
BLANK_DMI = {"sys_vendor": "", "board_name": "", "product_name": "",
             "product_sku": ""}


class _EC:
    def __init__(self, pid=None, fail=False):
        self.pid, self.fail = pid, fail

    def read(self, addr):
        assert addr == model.REG_PROJECT_ID, hex(addr)
        if self.fail:
            raise OSError("acpi_call gone")
        return self.pid


class DetectTest(unittest.TestCase):

    def dmi(self, fields):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = tmp.name
        for k, v in fields.items():
            with open(os.path.join(d, k), "w") as fh:
                fh.write(v + "\n")
        return d

    def detect(self, fields, ec=None):
        return model.detect(self.dmi(fields), ec)

    # -- agreement --------------------------------------------------------

    def test_g1_by_dmi_and_ec(self):
        m = self.detect(G1_DMI, _EC(0x19))
        self.assertEqual(m.key, "g1")
        self.assertIn("0x19", m.source)

    def test_g2_by_dmi_and_ec(self):
        m = self.detect(G2_DMI, _EC(0x1A))
        self.assertEqual(m.key, "g2")
        self.assertEqual(m.cpu, "amd")

    def test_dmi_alone_when_the_ec_is_not_reachable(self):
        self.assertEqual(self.detect(G2_DMI).key, "g2")
        self.assertEqual(self.detect(G1_DMI).key, "g1")

    def test_an_unreadable_ec_falls_back_to_dmi(self):
        self.assertEqual(self.detect(G2_DMI, _EC(fail=True)).key, "g2")

    def test_blank_dmi_after_a_flash_is_resolved_by_the_ec(self):
        self.assertEqual(self.detect(BLANK_DMI, _EC(0x19)).key, "g1")
        self.assertEqual(self.detect(BLANK_DMI, _EC(0x1A)).key, "g2")

    def test_a_board_name_without_a_generation_is_resolved_by_the_ec(self):
        fields = dict(G2_DMI, product_name="HYDROC-16", product_sku="")
        self.assertEqual(self.detect(fields).key, "unknown")
        self.assertEqual(self.detect(fields, _EC(0x1A)).key, "g2")

    # -- refusal ----------------------------------------------------------

    def test_disagreement_is_unknown(self):
        m = self.detect(G2_DMI, _EC(0x19))
        self.assertEqual(m.key, "unknown")
        self.assertIn("G2", m.why)
        self.assertIn("G1", m.why)

    def test_an_unknown_project_id_is_unknown_even_with_hydroc_dmi(self):
        m = self.detect(G1_DMI, _EC(0x42))
        self.assertEqual(m.key, "unknown")
        self.assertIn("0x42", m.why)

    def test_another_eluktronics_chassis_is_unknown(self):
        self.assertEqual(self.detect(MECH_DMI).key, "unknown")

    def test_another_vendor_is_unknown(self):
        self.assertEqual(self.detect(dict(G2_DMI, sys_vendor="TongFang")).key,
                         "unknown")

    def test_both_generations_named_is_unknown(self):
        fields = dict(G2_DMI, product_sku="HYDROC-16 G1")
        self.assertEqual(self.detect(fields).key, "unknown")


class ProfileTest(unittest.TestCase):
    """What each model may do. The G2 list grows one measured feature at a
    time; this test is where that is a deliberate act."""

    def test_g1_keeps_everything(self):
        self.assertIsNone(model.G1.ec_writable)
        for f in model.EC_FEATURES | {"gpu_mode"}:
            self.assertTrue(model.G1.allows(f), f)

    def test_g2_writes_only_the_mode_register(self):
        # Measured 2026-12-15: one write of 0x0751 is a whole mode switch.
        # Everything else waits for its own measurement.
        self.assertEqual(model.G2.ec_writable, frozenset({0x0751}))
        for f in model.EC_FEATURES - {"native_mode"}:
            self.assertFalse(model.G2.allows(f), f)
        self.assertTrue(model.G2.allows("native_mode"))

    def test_g2_switches_the_gpu_mode_without_the_ec(self):
        # Measured: the BIOS acts on the NVRAM byte and resyncs 0x072A itself.
        self.assertTrue(model.G2.allows("gpu_mode"))
        self.assertFalse(model.G2.may_write_ec(0x072A))

    def test_g2_never_gets_the_intel_tcc_offset(self):
        # 0x0786 is a fan PWM default on the G2; a TCC write there has been
        # reported to pin the machine at 20 W.
        self.assertFalse(model.G2.allows("tcc_offset"))
        self.assertFalse(model.G2.may_write_ec(0x0786))

    def test_unknown_writes_nothing(self):
        self.assertEqual(model.UNKNOWN.features, frozenset())
        self.assertFalse(model.UNKNOWN.may_write_ec(0x0727))


class EcBackstopTest(unittest.TestCase):
    """EC.write() refuses on its own, whichever caller forgot to check."""

    def tearDown(self):
        model.pin(model.G1)

    def test_g2_write_never_reaches_acpi_call(self):
        model.pin(model.G2)
        ec = EC()
        with mock.patch.object(EC, "_call") as call:
            with self.assertRaises(ECWriteRejected) as cm:
                ec.write(0x0786, 0x8A)
        call.assert_not_called()
        self.assertIn("HYDROC-16 G2", str(cm.exception))

    def test_g2_reads_still_work(self):
        model.pin(model.G2)
        with mock.patch.object(EC, "_call", return_value="0x1a"):
            self.assertEqual(EC().read(0x0740), 0x1A)

    def test_unknown_write_is_refused_with_the_reason(self):
        model.pin(dataclasses.replace(model.UNKNOWN,
                                      why="DMI says G2 but EC says G1"))
        with mock.patch.object(EC, "_call") as call:
            with self.assertRaises(ECWriteRejected) as cm:
                EC().write(0x0727, 0x40)
        call.assert_not_called()
        self.assertIn("EC says G1", str(cm.exception))

    def test_g1_writes_as_before(self):
        model.pin(model.G1)
        with mock.patch.object(EC, "_call", return_value="0x0") as call:
            EC().write(0x0727, 0x40)
        call.assert_called_once()


class CurrentTest(unittest.TestCase):

    def tearDown(self):
        model.pin(model.G1)

    def test_an_unidentified_answer_without_the_ec_is_not_cached(self):
        model.pin(None)
        with mock.patch.object(EC, "available", return_value=(False, "root")), \
             mock.patch.object(model, "detect",
                               return_value=model.UNKNOWN) as det:
            model.current()
            model.current()
        self.assertEqual(det.call_count, 2)

    def test_an_identified_answer_is_cached(self):
        model.pin(None)
        with mock.patch.object(EC, "available", return_value=(False, "root")), \
             mock.patch.object(model, "detect",
                               return_value=model.G2) as det:
            model.current()
            model.current()
        self.assertEqual(det.call_count, 1)


if __name__ == "__main__":
    unittest.main()
