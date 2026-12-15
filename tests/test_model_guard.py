# SPDX-License-Identifier: MIT
"""Which DMI fields identify this machine.

The guard read board_name and nothing else, and board_name is the single
least reliable field on this laptop. Prema Mod rewrites it to "HYDROC-16
powered by premamod.com"; a BIOS flash clears the DMI strings until they are
stamped back, and the vendor package ships AMIDEWIN tools for exactly that.

So a legitimate vendor firmware update could have left the daemon refusing to
run on the machine it was written for, with a message saying it was the wrong
model. Any of the three identifiers now satisfies it.

The G2 stamps the vendor as "Eluktronics Inc." and its board name carries no
generation, so the vendor is matched on its first word and the generation is
read from product_name/product_sku -- a G2 is accepted, and told that its EC
controls are read-only.

What must NOT change: sys_vendor still has to be Eluktronics. The guard exists
because EC register layouts differ between chassis, and writing HYDROC-16
addresses elsewhere could set anything at all.
"""

import os
import unittest
from unittest import mock

from hydroc import cli

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def dmi(**fields):
    """Stand in for /sys/class/dmi/id/<field>."""
    def read(path):
        return fields.get(os.path.basename(path), "")
    return mock.patch.object(cli, "_first_line", side_effect=read)


def row(**fields):
    """diagnose() runs every check; only the model row is under test here,
    and a MagicMock satisfies the hardware the others ask about."""
    with dmi(**fields):
        rows = cli.diagnose(mock.MagicMock())
    return next(r for r in rows if r["name"] == "supported model")


def supported(**fields):
    return row(**fields)["ok"]


class GuardTest(unittest.TestCase):

    def test_the_prema_board_name_is_accepted(self):
        """What this machine reads today."""
        self.assertTrue(supported(
            sys_vendor="ELUKTRONICS",
            board_name="HYDROC-16 powered by premamod.com",
            product_name="HYDROC-16", product_sku="HYDROC-16 G1"))

    def test_a_blank_board_name_after_a_flash_is_accepted(self):
        """The case this was written for: DMI cleared, product fields intact
        or restored first."""
        self.assertTrue(supported(
            sys_vendor="ELUKTRONICS", board_name="",
            product_name="HYDROC-16", product_sku="HYDROC-16 G1"))

    def test_a_tongfang_board_code_with_eluktronics_product_is_accepted(self):
        """If the stock BIOS stamps the ODM's own board code."""
        self.assertTrue(supported(
            sys_vendor="ELUKTRONICS", board_name="GM6IX9B",
            product_name="HYDROC-16", product_sku="HYDROC-16 G1"))

    def test_only_the_sku_surviving_is_enough(self):
        self.assertTrue(supported(
            sys_vendor="ELUKTRONICS", board_name="", product_name="",
            product_sku="HYDROC-16 G1"))

    def test_the_g2_as_it_ships_is_accepted(self):
        self.assertTrue(supported(
            sys_vendor="Eluktronics Inc.", board_name="HYDROC-16",
            product_name="HYDROC-16 G2", product_sku="HYDROC-16 G2"))

    def test_the_g2_is_told_its_ec_is_read_only(self):
        d = row(sys_vendor="Eluktronics Inc.", board_name="HYDROC-16",
                product_name="HYDROC-16 G2",
                product_sku="HYDROC-16 G2")["detail"]
        self.assertIn("HYDROC-16 G2", d)
        self.assertIn("read-only", d)

    def test_the_g1_detail_is_unchanged(self):
        d = row(sys_vendor="ELUKTRONICS",
                board_name="HYDROC-16 powered by premamod.com",
                product_name="HYDROC-16", product_sku="HYDROC-16 G1")["detail"]
        self.assertEqual(d, "ELUKTRONICS / HYDROC-16 G1")

    def test_no_generation_in_dmi_defers_to_the_ec(self):
        r = row(sys_vendor="Eluktronics Inc.", board_name="HYDROC-16",
                product_name="", product_sku="")
        self.assertTrue(r["ok"])
        self.assertIn("PROJECT_ID", r["detail"])

    def test_a_vendor_that_only_starts_with_the_name_is_refused(self):
        self.assertFalse(supported(
            sys_vendor="EluktronicsX", board_name="HYDROC-16",
            product_name="HYDROC-16 G2", product_sku="HYDROC-16 G2"))

    def test_another_vendor_is_still_refused(self):
        """The hard stop. Same chassis family, different brand, different EC
        stamping -- this is what the guard is for."""
        self.assertFalse(supported(
            sys_vendor="SchenkerTechnologiesGmbH", board_name="HYDROC-16",
            product_name="HYDROC-16", product_sku="HYDROC-16 G1"))

    def test_an_eluktronics_machine_that_is_not_a_hydroc_is_refused(self):
        self.assertFalse(supported(
            sys_vendor="ELUKTRONICS", board_name="MECH-15-G3R",
            product_name="MECH-15", product_sku="MECH-15 G3R"))

    def test_completely_blank_dmi_is_refused(self):
        """Absence is not identification."""
        self.assertFalse(supported(
            sys_vendor="", board_name="", product_name="", product_sku=""))


def installer_accepts(**fields):
    """Run the installer's hardware check against a fake DMI directory.
    True accepted, False refused."""
    import tempfile
    from install import install
    from install.platform import Abort
    with tempfile.TemporaryDirectory() as d:
        for k, v in fields.items():
            with open(os.path.join(d, k), "w") as fh:
                fh.write(v + "\n")
        with mock.patch("sys.stdout"):
            try:
                install.check_hardware(d)
                return True
            except Abort:
                return False


class InstallerAgreesTest(unittest.TestCase):
    """The installer runs before anything is installed and must not disagree
    with the daemon about what machine this is. It asks hydroc.model, so the
    cases here are the daemon's own, run through the installer."""

    CASES = [
        dict(sys_vendor="ELUKTRONICS",
             board_name="HYDROC-16 powered by premamod.com",
             product_name="HYDROC-16", product_sku="HYDROC-16 G1"),
        dict(sys_vendor="ELUKTRONICS", board_name="",
             product_name="HYDROC-16", product_sku="HYDROC-16 G1"),
        dict(sys_vendor="Eluktronics Inc.", board_name="HYDROC-16",
             product_name="HYDROC-16 G2", product_sku="HYDROC-16 G2"),
        dict(sys_vendor="ELUKTRONICS", board_name="MECH-15 G3R",
             product_name="MECH-15 G3R", product_sku=""),
        dict(sys_vendor="EluktronicsX", board_name="HYDROC-16",
             product_name="HYDROC-16 G2", product_sku=""),
        dict(sys_vendor="SchenkerTechnologies", board_name="HYDROC-16",
             product_name="", product_sku=""),
        dict(sys_vendor="", board_name="", product_name="", product_sku=""),
    ]

    def setUp(self):
        p = mock.patch.dict(os.environ)
        p.start()
        self.addCleanup(p.stop)
        os.environ.pop("HYDROC_ASSUME_SUPPORTED", None)

    def test_it_agrees_with_doctor_on_every_case(self):
        for c in self.CASES:
            self.assertEqual(installer_accepts(**c), supported(**c), c)

    def test_the_g2_is_accepted_and_told_its_ec_is_read_only(self):
        import io
        import tempfile
        from install import install
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as d, mock.patch("sys.stdout", out):
            for k, v in self.CASES[2].items():
                with open(os.path.join(d, k), "w") as fh:
                    fh.write(v)
            install.check_hardware(d)
        self.assertIn("read-only", out.getvalue())

    def test_a_refusal_mentions_re_stamping(self):
        """Otherwise the failure after a firmware flash reads as 'wrong
        laptop', which is the one thing it is not."""
        from install import install
        from install.platform import Abort
        with mock.patch("sys.stdout"), self.assertRaises(Abort) as cm:
            install.check_hardware("/nonexistent")
        self.assertIn("re-stamping", cm.exception.why)


if __name__ == "__main__":
    unittest.main()


class OverrideTest(unittest.TestCase):
    """HYDROC_ASSUME_SUPPORTED exists for blank DMI after a firmware flash.

    It is an environment variable and not a relaxed default on purpose. The
    guard cannot be reduced to "is this an Eluktronics machine", because that
    also describes the owner's Mech 15 G3R -- a different chassis, a different
    EC map, and one we intend to probe. Writing HYDROC-16 fan tables there is
    exactly the accident the guard prevents.
    """

    BLANK = dict(sys_vendor="ELUKTRONICS", board_name="",
                 product_name="", product_sku="")

    def test_blank_dmi_is_refused_without_the_override(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("HYDROC_ASSUME_SUPPORTED", None)
            self.assertFalse(supported(**self.BLANK))

    def test_the_override_lets_it_through(self):
        with mock.patch.dict(os.environ, {"HYDROC_ASSUME_SUPPORTED": "1"}):
            self.assertTrue(supported(**self.BLANK))

    def test_the_override_stays_visible_in_the_detail(self):
        """A clean-looking pass under an override is how someone later
        believes the hardware was verified when it was asserted."""
        with mock.patch.dict(os.environ, {"HYDROC_ASSUME_SUPPORTED": "1"}):
            d = row(**self.BLANK)["detail"]
        self.assertIn("NOT identified", d)
        self.assertIn("HYDROC_ASSUME_SUPPORTED", d)

    def test_a_real_match_does_not_mention_the_override(self):
        with mock.patch.dict(os.environ, {"HYDROC_ASSUME_SUPPORTED": "1"}):
            d = row(sys_vendor="ELUKTRONICS",
                    board_name="HYDROC-16 powered by premamod.com",
                    product_name="HYDROC-16",
                    product_sku="HYDROC-16 G1")["detail"]
        self.assertNotIn("HYDROC_ASSUME_SUPPORTED", d)

    def test_only_an_exact_1_enables_it(self):
        for v in ("0", "", "yes", "true"):
            with mock.patch.dict(os.environ,
                                 {"HYDROC_ASSUME_SUPPORTED": v}):
                self.assertFalse(supported(**self.BLANK),
                                 f"{v!r} should not enable the override")

    def test_the_installer_offers_the_same_hatch(self):
        with mock.patch.dict(os.environ, {"HYDROC_ASSUME_SUPPORTED": "1"}):
            self.assertTrue(installer_accepts(**self.BLANK))
        with mock.patch.dict(os.environ, {"HYDROC_ASSUME_SUPPORTED": "yes"}):
            self.assertFalse(installer_accepts(**self.BLANK))
