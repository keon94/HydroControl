# SPDX-License-Identifier: MIT
"""The real files in config/: they load, the schemas document themselves,
and the data says what today's code says.

G1Agrees compares the G1's YAML with the Python it replaces, so moving a
number from code to data couldn't change it; it goes with that code in
migration step 5. The G2's code reads config/ itself since step 4, so there
is nothing left to compare it with.
"""

import os
import unittest

from tests import REPO_ROOT
from tests.machines.fake_machine import G1_KEY, G2_DMI, G2_KEY
from vendors import loader

CONFIG = os.path.join(REPO_ROOT, "config")

G1_DMI = {"sys_vendor": "ELUKTRONICS", "board_name": "GM6IX9B",
          "product_name": "HYDROC-16", "product_sku": "HYDROC-16 G1"}


def _config():
    return loader.load()


class Files(unittest.TestCase):
    def test_everything_loads(self):
        config = _config()
        self.assertEqual(sorted(config.variants),
                         [G1_KEY, G2_KEY])
        self.assertEqual(sorted(config.chassis), ["uniwill"])

    def test_every_yaml_file_parses_strictly(self):
        found = 0
        for top, _dirs, files in os.walk(CONFIG):
            for name in files:
                if name.endswith(".yaml"):
                    loader.load_yaml(os.path.join(top, name))
                    found += 1
        self.assertGreaterEqual(found, 5)

    def test_every_brand_directory_is_a_brand_schema(self):
        brands = sorted(d for d in os.listdir(os.path.join(CONFIG, "brands"))
                        if os.path.isdir(os.path.join(CONFIG, "brands", d)))
        schemas = sorted(n[:-5] for n in os.listdir(os.path.join(CONFIG, "schema", "brands")))
        self.assertEqual(brands, schemas)

    def test_the_g1_is_untested_and_the_g2_is_not(self):
        v = _config().variants
        self.assertIn("no G1 left", v[G1_KEY].untested)
        self.assertIsNone(v[G2_KEY].untested)
        self.assertFalse([k for k, x in v.items() if x.refused])

    def test_each_has_its_machine_file(self):
        v = _config().variants
        g2 = v[G2_KEY]
        self.assertEqual(g2.driver_file, os.path.join(
            REPO_ROOT, "patches", "brands", "eluktronics",
            "hydroc-16-g2-amd-ryzen_9955hx3d-nvidia-rtx_5090.h"))
        # Evidence-backed only: no cTGP, charge limit, touchpad or powershare.
        self.assertEqual(g2.driver_flags, {
            "fn_lock", "super_key", "battery_charge_modes", "cpu_temp", "gpu_temp",
            "primary_fan", "secondary_fan", "ac_auto_boot"})
        # What this project's G1 ran with, cTGP included (its gpu_power is
        # the driver's).
        self.assertEqual(v[G1_KEY].driver_flags, {
            "fn_lock", "super_key", "touchpad_toggle", "battery_charge_limit",
            "battery_charge_modes", "cpu_temp", "gpu_temp", "primary_fan",
            "secondary_fan", "nvidia_ctgp_control", "ac_auto_boot", "usb_powershare"})

    def test_the_g1_machine_file_binds_a_g1(self):
        from vendors.chassis.uniwill import driver
        with open(_config().variants[G1_KEY].driver_file) as fh:
            machine = driver.parse(fh.read())
        for m in machine.matches:
            self.assertTrue(m.accepts(G1_DMI[m.field]), m)

    def test_the_g2_machine_file_binds_this_machine(self):
        from vendors.chassis.uniwill import driver
        g2 = _config().variants[G2_KEY]
        with open(g2.driver_file) as fh:
            machine = driver.parse(fh.read())
        for m in machine.matches:
            self.assertTrue(m.accepts(G2_DMI[m.field]), m)

    def test_the_g2_firmware_is_this_machines(self):
        g2 = _config().variants[G2_KEY]
        r = loader.resolve(g2, loader.firmware_from_dmi(G2_DMI))
        self.assertEqual((r.ec, r.bios), ("base", "base"))


class Identification(unittest.TestCase):
    """With the DMI strings each machine reports, and the EC's project ID."""

    def identify(self, dmi, project_id):
        return loader.identify(_config(), dmi, lambda chassis: {"project_id": project_id})

    def test_a_g2(self):
        self.assertEqual(self.identify(G2_DMI, 0x1A).variant.key, G2_KEY)

    def test_a_g1_is_recognised(self):
        found = self.identify(G1_DMI, 0x19).variant
        self.assertEqual(found.key, G1_KEY)
        self.assertIsNone(found.refused)
        self.assertIn("no G1 left", found.untested)

    def test_dmi_and_ec_disagreeing(self):
        self.assertIsNone(self.identify(G2_DMI, 0x19).variant)
        self.assertIsNone(self.identify(G1_DMI, 0x1A).variant)

    def test_another_eluktronics(self):
        mech = {"sys_vendor": "ELUKTRONICS", "board_name": "MECH-15 G3R",
                "product_name": "MECH-15 G3R", "product_sku": "MECH-15 G3R"}
        self.assertIsNone(self.identify(mech, 0x19).variant)

    def test_the_ec_unread(self):
        found = loader.identify(_config(), G2_DMI, lambda chassis: None)
        self.assertIsNone(found.variant)


class Descriptions(unittest.TestCase):
    """Every field at every level says what it is: the schemas are the
    documentation of the format."""

    # Keywords whose values are subschemas that describe data. A subschema
    # that is only a $ref is described where it points.
    ONE = ("additionalProperties", "items", "propertyNames")
    MANY = ("properties", "$defs")

    def missing(self, schema, at):
        out = []
        for key in self.MANY:
            for name, sub in schema.get(key, {}).items():
                out += self.check(sub, f"{at}/{key}/{name}", ref_ok=(key == "$defs"))
        for key in self.ONE:
            sub = schema.get(key)
            if isinstance(sub, dict):
                out += self.check(sub, f"{at}/{key}", ref_ok=True)
        for i, sub in enumerate(schema.get("prefixItems", [])):
            out += self.check(sub, f"{at}/prefixItems/{i}", ref_ok=False)
        return out

    def check(self, sub, at, ref_ok):
        if ref_ok and set(sub) == {"$ref"}:
            return []
        out = [] if isinstance(sub.get("description"), str) and sub["description"].strip() else [at]
        return out + self.missing(sub, at)

    def test_every_field_has_a_description(self):
        schemas = loader.load_schemas()
        docs = {"core": schemas.core}
        docs.update({f"chassis/{k}": v for k, v in schemas.chassis.items()})
        docs.update({f"brands/{k}": v for k, v in schemas.brands.items()})
        for name, doc in docs.items():
            with self.subTest(schema=name):
                self.assertTrue(doc.get("description"))
                self.assertEqual(self.missing(doc, name), [])

    def test_the_check_finds_a_missing_one(self):
        doc = {"description": "d", "properties": {
            "a": {"description": "d", "items": {"type": "string"}},
            "b": {"$ref": "#/$defs/x"}}}
        self.assertEqual(self.missing(doc, "t"), ["t/properties/a/items", "t/properties/b"])


class G1Agrees(unittest.TestCase):
    """config/ against the G1's frozen register code (tools/diagnostics/hydroc16_g1/g1)."""

    def setUp(self):
        self.v = loader.flatten(_config().variants[G1_KEY].data)

    def test_modes_and_fan_curves(self):
        from tools.diagnostics.hydroc16_g1.g1 import modes as nativemode
        self.assertEqual({k: m["value"] for k, m in self.v["modes"].items()},
                         nativemode.G1.writes)
        self.assertEqual(tuple(self.v["mode_cycle"]), nativemode.G1.cycle)
        self.assertEqual(self.v["fan_curve"]["mode_tables"], nativemode.CURVES)

    def test_registers(self):
        from tools.diagnostics.hydroc16_g1.g1 import ec
        from tools.diagnostics.hydroc16_g1.g1 import modes as nativemode
        r = self.v["registers"]
        same = {
            "mode": nativemode.REG_FAN_MODE, "custom_latch": ec.REG_CUSTOM_PROFILE,
            "ap_oem": ec.REG_AP_OEM, "charge": ec.REG_OEM_4, "charge_ctrl": ec.REG_CHARGE_CTRL,
            "pl1": ec.REG_PL1_SETTING, "pl2": ec.REG_PL2_SETTING, "pl4": ec.REG_PL4_SETTING,
            "tcc_offset": ec.REG_TCC_OFFSET, "fan_caps": ec.REG_FAN_CTRL,
            "limits_balanced": nativemode.EC_LIMITS["balanced"]["pl1"],
            "limits_office": nativemode.EC_LIMITS["office"]["pl1"],
            "limits_beast": nativemode.EC_LIMITS["beast"]["pl1"],
            "tcc_defaults": ec.REG_TCC_DEFAULTS["balanced"],
            "turbo_live": ec.REG_TURBO, "pl1_live": ec.REG_PL1_LIVE,
            "pl2_live": ec.REG_PL2_LIVE, "pl3_live": ec.REG_PL3_LIVE,
            "pl4_live": ec.REG_PL4_LIVE, "charge_cycles": ec.REG_CYCLE_LO,
        }
        for name, addr in same.items():
            with self.subTest(register=name):
                self.assertEqual(r[name]["addr"], addr)
        self.assertEqual(r["custom_latch"]["fields"]["armed"]["bit"],
                         ec.BIT_CUSTOM_PROFILE.bit_length() - 1)
        self.assertEqual(r["custom_latch"]["fields"]["double_pl4"]["bit"],
                         ec.BIT_DOUBLE_PL4.bit_length() - 1)
        self.assertEqual(r["mode"]["fields"]["fan_boost"]["bit"],
                         nativemode.BIT_FAN_BOOST.bit_length() - 1)


if __name__ == "__main__":
    unittest.main()
