# SPDX-License-Identifier: MIT
"""The installer's and the doctor's hard stop: is this a machine in config/?

Both run before the chassis can be read (the installer sets up acpi_call;
the doctor may not be root), so both ask DMI alone, through one function
(engine.core.machine.by_dmi) -- and so they cannot disagree. The daemon confirms
the machine from its EC before writing anything, so a pass here is never a
write there.

What the stop is for hasn't changed: EC register layouts differ between
chassis, and writing HYDROC-16 addresses elsewhere could set anything at
all. A machine config/ refuses is stopped too, with the reason; one it
marks untested (the G1) passes, and says so.
"""

import os
import tempfile
import unittest
from unittest import mock

from engine.core import machine
from engine.support.health import diagnose
from tests.machines.fake_machine import G2_KEY
from vendors import loader
from vendors.models import Silicon, Variant

G2 = dict(sys_vendor="Eluktronics Inc.", board_name="HYDROC-16",
          product_name="HYDROC-16 G2", product_sku="HYDROC-16 G2")
G1 = dict(sys_vendor="ELUKTRONICS", board_name="HYDROC-16 powered by premamod.com",
          product_name="HYDROC-16", product_sku="HYDROC-16 G1")
BLANK = dict(sys_vendor="ELUKTRONICS", board_name="", product_name="",
             product_sku="")


def dmi_dir(test, fields) -> str:
    d = tempfile.TemporaryDirectory()
    test.addCleanup(d.cleanup)
    for k, v in fields.items():
        with open(os.path.join(d.name, k), "w") as fh:
            fh.write(v + "\n")
    return d.name


def refused():
    """config/ refuses no variant now: one made so, for the stop's sake."""
    return mock.patch.object(Variant, "refused", new_callable=mock.PropertyMock,
                             return_value="kept as a record")


def row(test, **fields):
    """diagnose() runs every check; only the model row is under test here,
    and a MagicMock satisfies the hardware the others ask about."""
    d = dmi_dir(test, fields)
    real = machine.by_dmi
    with mock.patch.object(machine, "by_dmi", lambda: real(d)):
        rows = diagnose(mock.MagicMock())
    return next(r for r in rows if r["name"] == "supported model")


def installer_accepts(test, **fields):
    """True accepted, False refused."""
    from install import install
    from install.platform import Abort, Platform
    d = dmi_dir(test, fields)
    with mock.patch("sys.stdout"):
        try:
            install.check_hardware(Platform(), d)
            return True
        except Abort:
            return False


class Clean(unittest.TestCase):

    def setUp(self):
        p = mock.patch.dict(os.environ)
        p.start()
        self.addCleanup(p.stop)
        os.environ.pop("OPENCHASSIS_ASSUME_SUPPORTED", None)
        # DMI alone is under test: the CPU and GPU, unread, aren't checked.
        p = mock.patch.object(loader, "read_hardware", return_value=Silicon())
        p.start()
        self.addCleanup(p.stop)


class VerdictTest(Clean):

    def verdict(self, **fields):
        return machine.by_dmi(dmi_dir(self, fields))

    def test_the_g2_as_it_ships(self):
        v = self.verdict(**G2)
        self.assertTrue(v.supported)
        self.assertEqual(v.variant.key, G2_KEY)

    def test_the_g1_is_found_and_untested(self):
        v = self.verdict(**G1)
        self.assertTrue(v.supported)
        self.assertEqual(v.variant.name, "HYDROC-16 G1")
        self.assertIn("no G1 left", v.variant.untested)

    def test_a_refused_variant_is_found_and_refused(self):
        with refused():
            v = self.verdict(**G1)
            self.assertFalse(v.supported)
        self.assertEqual(v.why, "kept as a record")

    def test_another_vendor_is_nothing(self):
        """The hard stop. Same chassis family, different brand stamping."""
        v = self.verdict(**dict(G2, sys_vendor="SchenkerTechnologiesGmbH"))
        self.assertIsNone(v.variant)
        self.assertEqual(v.shown, "HYDROC-16 G2")

    def test_an_eluktronics_machine_that_is_not_a_hydroc_is_nothing(self):
        self.assertIsNone(self.verdict(
            sys_vendor="ELUKTRONICS", board_name="MECH-15-G3R",
            product_name="MECH-15", product_sku="MECH-15 G3R").variant)

    def test_blank_dmi_is_nothing(self):
        """Absence is not identification."""
        v = self.verdict(**BLANK)
        self.assertIsNone(v.variant)
        self.assertEqual(v.shown, "unknown")

    def test_a_broken_config_is_said_to_be_one(self):
        with mock.patch.object(machine.loader, "load",
                               side_effect=machine.loader.ConfigError(["PyYAML is not installed"])):
            v = machine.by_dmi(dmi_dir(self, G2))
        self.assertIsNone(v.variant)
        self.assertIn("PyYAML", v.config_error)


class DoctorTest(Clean):

    def test_the_g2_passes_by_name(self):
        r = row(self, **G2)
        self.assertTrue(r["ok"])
        self.assertEqual(r["detail"], "Eluktronics Inc. / HYDROC-16 G2")

    def test_the_g1_passes_and_says_its_untested(self):
        r = row(self, **G1)
        self.assertTrue(r["ok"])
        self.assertIn("HYDROC-16 G1", r["detail"])
        self.assertIn("untested on this model", r["detail"])

    def test_a_refused_variant_fails_with_the_reason(self):
        with refused():
            r = row(self, **G1)
        self.assertFalse(r["ok"])
        self.assertIn("kept as a record", r["detail"])

    def test_a_refusal_mentions_re_stamping(self):
        """Otherwise the failure after a firmware flash reads as 'wrong
        laptop', which is the one thing it is not."""
        self.assertIn("re-stamp", row(self, **BLANK)["remedy"])

    def test_a_missing_dependency_is_named_as_the_fix(self):
        with mock.patch.object(machine.loader, "load",
                               side_effect=machine.loader.ConfigError(["PyYAML is not installed"])):
            r = row(self, **G2)
        self.assertFalse(r["ok"])
        self.assertIn("PyYAML", r["detail"])
        self.assertIn("python3-pyyaml", r["remedy"])


class InstallerAgreesTest(Clean):
    """The installer must not disagree with the doctor about what machine
    this is."""

    CASES = [G2, G1, BLANK,
             dict(G2, sys_vendor="EluktronicsX"),
             dict(sys_vendor="ELUKTRONICS", board_name="MECH-15 G3R",
                  product_name="MECH-15 G3R", product_sku=""),
             dict(sys_vendor="", board_name="", product_name="", product_sku="")]

    def test_it_agrees_with_the_doctor_on_every_case(self):
        for c in self.CASES:
            with self.subTest(c=c):
                self.assertEqual(installer_accepts(self, **c), row(self, **c)["ok"])

    def test_a_refusal_mentions_re_stamping(self):
        from install import install
        from install.platform import Abort, Platform
        with mock.patch("sys.stdout"), self.assertRaises(Abort) as cm:
            install.check_hardware(Platform(), "/nonexistent")
        self.assertIn("re-stamping", cm.exception.why)


class OverrideTest(Clean):
    """OPENCHASSIS_ASSUME_SUPPORTED exists for blank DMI after a firmware flash.

    An environment variable and not a relaxed default on purpose: "is this
    an Eluktronics machine" also describes a Mech 15 G3R, a different chassis
    with a different EC map. And it chooses nothing: the daemon still writes
    nothing to a machine it can't identify.
    """

    def test_blank_dmi_is_refused_without_it(self):
        self.assertFalse(row(self, **BLANK)["ok"])

    def test_it_lets_unidentified_dmi_through(self):
        with mock.patch.dict(os.environ, {"OPENCHASSIS_ASSUME_SUPPORTED": "1"}):
            self.assertTrue(row(self, **BLANK)["ok"])

    def test_it_stays_visible_in_the_detail(self):
        """A clean-looking pass under an override is how someone later
        believes the hardware was verified when it was asserted."""
        with mock.patch.dict(os.environ, {"OPENCHASSIS_ASSUME_SUPPORTED": "1"}):
            d = row(self, **BLANK)["detail"]
        self.assertIn("NOT identified", d)
        self.assertIn("OPENCHASSIS_ASSUME_SUPPORTED", d)

    def test_a_real_match_does_not_mention_it(self):
        with mock.patch.dict(os.environ, {"OPENCHASSIS_ASSUME_SUPPORTED": "1"}):
            d = row(self, **G2)["detail"]
        self.assertNotIn("OPENCHASSIS_ASSUME_SUPPORTED", d)

    def test_it_does_not_unrefuse_a_refused_machine(self):
        with mock.patch.dict(os.environ, {"OPENCHASSIS_ASSUME_SUPPORTED": "1"}):
            with refused():
                self.assertFalse(row(self, **G1)["ok"])
                self.assertFalse(installer_accepts(self, **G1))

    def test_only_an_exact_1_enables_it(self):
        for v in ("0", "", "yes", "true"):
            with mock.patch.dict(os.environ, {"OPENCHASSIS_ASSUME_SUPPORTED": v}):
                self.assertFalse(row(self, **BLANK)["ok"], v)

    def test_the_installer_offers_the_same_hatch(self):
        with mock.patch.dict(os.environ, {"OPENCHASSIS_ASSUME_SUPPORTED": "1"}):
            self.assertTrue(installer_accepts(self, **BLANK))
        with mock.patch.dict(os.environ, {"OPENCHASSIS_ASSUME_SUPPORTED": "yes"}):
            self.assertFalse(installer_accepts(self, **BLANK))


if __name__ == "__main__":
    unittest.main()
