# SPDX-License-Identifier: MIT
"""vendors.loader: every rule it enforces, one test each, on small fixtures.

Each fixture is a temporary config/ holding the real schemas and chassis
file, plus one family file for a made-up brand ("Acme") with its own brand
schema. So these test the rules and the real schemas together, and the real
machine files (tests/machines/test_config.py) can change without breaking
them.
"""

import copy
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

from tests import REPO_ROOT
from vendors import loader
from vendors.models import Firmware, Gpu, Silicon

REAL = os.path.join(REPO_ROOT, "config")

BRAND_SCHEMA = {
    "$schema": loader.DRAFT,
    "$id": "urn:hydrocontrol:schema:brand:acme",
    "description": "Acme.",
    "type": "object",
    "$defs": {"variant": {
        "description": "What only Acme variants have.",
        "type": "object",
        "properties": {"ble_name": {"description": "The dock's name.", "type": "string"}},
    }},
}

R1 = "r1-amd-ryzen_1-nvidia-rtx_1"         # VARIANT's part of the key
VARIANT = {
    "model": "r1", "cpu_vendor": "amd", "cpu_models": ["ryzen_1"],
    "gpu_vendor": "nvidia", "gpu_models": ["rtx_1"],
    "name": "Rocket 1",
    "match": {"dmi": {"sys_vendor": ["Acme"], "product_name": ["Rocket 1"]},
              "chassis": {"project_id": 0x30}},
    "ec": {
        "versions": ["1.00"],
        "registers": {
            "mode": {"addr": 0x0751, "access": "rw"},
            "record": {"addr": 0x07E8, "access": "ro", "fields": {"fast": {"bit": 4}}},
            "table": {"addr": 0x0F00, "length": 16, "access": "ro"},
        },
        "modes": {
            "fast": {"value": 0x30, "reads": [0x10], "label": "Fast", "description": "Fast."},
            "slow": {"value": 0x20, "label": "Slow", "description": "Slow."},
        },
        "mode_cycle": ["fast", "slow"],
    },
    "bios": {"versions": ["B1"]},
}
# Which section a variant() keyword goes to; the rest are the variant's own.
EC_FIELDS = ("registers", "modes", "mode_cycle", "fan_curve", "gpu_power", "cpu_temp_limit")
BIOS_FIELDS = ("cpu_power", "gpu_mode")


TABLE = [[55, 0, 0]] + [[255, 255, 50]] * 15
FAN_CURVE = {"fans": ["cpu", "gpu"], "switch": "plain", "duty_full": 200, "settle_ms": 50,
             "min_points": 3, "max_points": 15, "min_duty": 25, "max_temp_c": 105}
LIMIT = {"label": "PL1", "min_w": 15, "max_w": 125}


def ec_cpu_power(**route):
    """A cpu_power block on the ec route, for the fixture's registers."""
    return {"via": "ec", "limits": {"sustained": dict(LIMIT)},
            "ec": {"latch": {"register": "record", "field": "fast"},
                   "registers": {"sustained": {"register": "mode"}}, **route}}


def family(variant=None, **top):
    doc = {"brand": "Acme", "family": "Rocket", "chassis": "uniwill",
           "variants": [copy.deepcopy(VARIANT if variant is None else variant)]}
    doc.update(top)
    return doc


def variant(**changes):
    """VARIANT with `changes`, each section's fields put in its section."""
    v = copy.deepcopy(VARIANT)
    for k, val in changes.items():
        part = "ec" if k in EC_FIELDS else "bios" if k in BIOS_FIELDS else None
        (v[part] if part else v)[k] = val
    return v


def refused(v=None):
    v = copy.deepcopy(VARIANT if v is None else v)
    v["refused"] = "No Rocket 1 is left to check it on."
    return v


class Fixture(unittest.TestCase):
    """A temporary config/ with the real schemas and chassis file."""

    def setUp(self):
        # config/ inside a private root: patches/ is looked for beside it.
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        self.dir = os.path.join(self.root, "config")
        shutil.copytree(os.path.join(REAL, "schema"), os.path.join(self.dir, "schema"))
        shutil.copytree(os.path.join(REAL, "chassis"), os.path.join(self.dir, "chassis"))
        self.write("schema/brands/acme.yaml", BRAND_SCHEMA)
        os.makedirs(os.path.join(self.dir, "brands", "acme"))

    def write(self, rel, content):
        path = os.path.join(self.dir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            # JSON is YAML, and keeps integers integers.
            fh.write(content if isinstance(content, str) else json.dumps(content))

    def load(self, doc=None, rel="brands/acme/rocket.yaml"):
        self.write(rel, family() if doc is None else doc)
        return loader.load(self.dir)

    def rejected(self, doc=None, *, says, rel="brands/acme/rocket.yaml"):
        with self.assertRaises(loader.ConfigError) as cm:
            self.load(doc, rel)
        text = str(cm.exception)
        self.assertIn(says, text)
        return text


class Valid(Fixture):
    def test_the_fixture_loads(self):
        config = self.load()
        self.assertEqual(list(config.variants), [f"acme/rocket/{R1}"])
        v = config.variants[f"acme/rocket/{R1}"]
        self.assertEqual((v.name, v.chassis, v.path),
                         ("Rocket 1", "uniwill", os.path.join("brands", "acme", "rocket.yaml")))
        self.assertIsNone(v.refused)

    def test_a_brand_field_its_schema_defines_is_accepted(self):
        self.load(family(variant(ble_name="Rocket dock")))

    def test_a_refused_variant_loads_refused(self):
        config = self.load(family(refused()))
        self.assertIn("No Rocket 1 is left", config.variants[f"acme/rocket/{R1}"].refused)


class Schema(Fixture):
    """Unknown fields at every level, and wrong shapes, through the three
    schemas combined."""

    def test_typo_at_the_top(self):
        self.rejected(family(lpq=1), says="'lpq' was unexpected")

    def test_typo_in_a_variant(self):
        self.rejected(family(variant(fan_curvez={})), says="'fan_curvez' was unexpected")

    def test_typo_in_a_register(self):
        v = variant()
        v["ec"]["registers"]["mode"]["acess"] = "rw"
        self.rejected(family(v), says="registers/mode")

    def test_typo_in_match(self):
        v = variant()
        v["match"]["chasis"] = {"project_id": 1}
        self.rejected(family(v), says="'chasis' was unexpected")

    def test_typo_in_the_chassis_part_of_match(self):
        v = variant()
        v["match"]["chassis"]["project"] = 1
        self.rejected(family(v), says="'project' was unexpected")

    def test_the_chassis_part_of_match_is_required(self):
        v = variant()
        del v["match"]["chassis"]
        self.rejected(family(v), says="'chassis' is a required property")

    def test_unknown_dmi_field(self):
        v = variant()
        v["match"]["dmi"]["product_nmae"] = ["x"]
        self.rejected(family(v), says="product_nmae")

    def test_wrong_chassis_shape(self):
        bad = TABLE[:15] + [[255, 255]]
        v = variant(fan_curve={**FAN_CURVE, "mode_tables": {"fast": {"cpu": bad, "gpu": TABLE}}})
        self.rejected(family(v), says="fan_curve/mode_tables/fast/cpu")

    def test_wrong_brand_shape(self):
        self.rejected(family(variant(ble_name=5)), says="ble_name: 5 is not of type 'string'")

    def test_a_field_no_level_defines(self):
        self.rejected(family(variant(lpp={})), says="'lpp' was unexpected")

    def test_missing_core_field(self):
        v = variant()
        del v["name"]
        self.rejected(family(v), says="'name' is a required property")

    def test_a_route_for_another_capability_is_refused(self):
        cp = {"via": "smu", "limits": {"sustained": LIMIT},
              "smu": {"codename": 23, "commands": {"sustained": [{"mailbox": "mp1", "op": 1}]}},
              "ec": ec_cpu_power()["ec"]}
        self.rejected(family(variant(cpu_power=cp)), says="cpu_power")

    def test_the_route_it_names_is_required(self):
        self.rejected(family(variant(gpu_power={"via": "ec", "min_w": 0, "max_w": 5})),
                      says="'ec' is a required property")

    def test_access_is_ro_or_rw(self):
        v = variant()
        v["ec"]["registers"]["mode"]["access"] = "wo"
        self.rejected(family(v), says="registers/mode/access")


class Yaml(Fixture):
    """What PyYAML does quietly, refused loudly."""

    TEXT = """\
brand: Acme
family: Rocket
chassis: uniwill
variants:
  - model: r1
    cpu_vendor: {cpu}
    cpu_models: [ryzen_1]
    gpu_vendor: nvidia
    gpu_models: [rtx_1]
    name: Rocket 1
    match:
      dmi: {{ sys_vendor: [Acme] }}
      chassis: {{ project_id: 0x30 }}
    ec:
      versions: [{ec}]
      modes:
        fast: {{ value: 0x30, label: Fast, description: Fast. }}
    bios:
      versions: [B1]
{extra}"""

    def text(self, cpu="amd", ec='"1.50"', extra=""):
        return self.TEXT.format(cpu=cpu, ec=ec, extra=extra)

    def test_the_text_fixture_loads(self):
        self.load(self.text())

    def test_unquoted_ec_version(self):
        self.rejected(self.text(ec="1.50"), says="ec/versions/0: 1.5 is not valid")

    def test_cpu_no(self):
        self.rejected(self.text(cpu="no"), says="False is not one of")

    def test_a_number_as_a_key(self):
        text = self.rejected(self.text(extra="    reads_as: { 0x10: fast }\n"),
                             says="numbers are values, never keys")
        self.assertIn("rocket.yaml, line 20: key", text)

    def test_duplicate_key(self):
        self.rejected(self.text(extra="    name: Rocket 2\n"), says="duplicate key 'name'")

    def test_no_python_objects(self):
        self.rejected(self.text(extra="    description: !!python/object/apply:os.getcwd []\n"),
                      says="python/object")


class Paths(Fixture):
    def test_brand_names_its_directory(self):
        self.rejected(family(brand="Acme Corp"), says="belongs in brands/acme-corp/")

    def test_family_names_its_file(self):
        self.rejected(family(), rel="brands/acme/rocket-2.yaml", says="belongs in rocket.yaml")

    def test_a_family_file_outside_a_brand_directory(self):
        self.rejected(family(), rel="brands/rocket.yaml", says="belongs in brands/<brand>/")

    def test_unknown_chassis(self):
        self.rejected(family(chassis="clevo"), says="no schema config/schema/chassis/clevo.yaml")

    def test_brand_without_a_schema(self):
        self.rejected(family(brand="Zeta"), rel="brands/zeta/rocket.yaml",
                      says="no schema config/schema/brands/zeta.yaml")

    def test_every_problem_is_reported(self):
        self.write("brands/acme/other.yaml", family(family="Other", lpq=1))
        text = self.rejected(family(variant(fan_curvez={})), says="fan_curvez")
        self.assertIn("lpq", text)


class Registers(Fixture):
    def reg(self, **reg):
        v = variant()
        v["ec"]["registers"]["extra"] = reg
        return family(v)

    def test_width_needs_endian(self):
        self.rejected(self.reg(addr=0x0400, access="ro", width=2), says="width and endian go together")

    def test_endian_needs_width(self):
        self.rejected(self.reg(addr=0x0400, access="ro", endian="little"),
                      says="width and endian go together")

    def test_length_and_width_exclude_each_other(self):
        self.rejected(self.reg(addr=0x0400, access="ro", length=2, width=2, endian="big"),
                      says="exclude each other")

    def test_a_table_has_no_fields(self):
        self.rejected(self.reg(addr=0x0400, access="ro", length=2, fields={"a": {"bit": 0}}),
                      says="a table (length) has no fields")

    def test_a_field_fits_its_register(self):
        self.rejected(self.reg(addr=0x0400, access="ro", fields={"a": {"bit": 6, "width": 3}}),
                      says="bits 6..8 don't fit in 8 bits")

    def test_a_field_fits_a_wide_register(self):
        self.load(self.reg(addr=0x0400, access="ro", width=2, endian="little",
                           fields={"a": {"bit": 8, "width": 8}}))

    def test_fields_dont_overlap(self):
        self.rejected(self.reg(addr=0x0400, access="ro",
                               fields={"a": {"bit": 4, "width": 2}, "b": {"bit": 5}}),
                      says="fields/b: overlaps another field")

    def test_two_names_for_one_address(self):
        text = self.rejected(self.reg(addr=0x0751, access="ro"), says="share address 0x0751")
        self.assertIn("extra and mode", text)

    def test_a_register_inside_a_table(self):
        self.rejected(self.reg(addr=0x0F0F, access="rw"), says="share address 0x0F0F")

    def test_a_register_just_past_a_table(self):
        self.load(self.reg(addr=0x0F10, access="rw"))


class Modes(Fixture):
    def test_a_value_reads_as_one_mode(self):
        v = variant()
        v["ec"]["modes"]["slow"]["reads"] = [0x10]
        self.rejected(family(v), says="0x10 already reads as fast")

    def test_a_value_selects_one_mode(self):
        v = variant()
        v["ec"]["modes"]["slow"]["value"] = 0x30
        self.rejected(family(v), says="0x30 already reads as fast")

    def test_the_cycle_lists_modes(self):
        self.rejected(family(variant(mode_cycle=["fast", "turbo"])),
                      says="'turbo' is not one of modes")

    def test_a_cycle_needs_modes(self):
        v = variant()
        del v["ec"]["modes"]
        self.rejected(family(v), says="mode_cycle: there are no modes")

    def test_the_cycle_has_no_repeats(self):
        self.rejected(family(variant(mode_cycle=["fast", "fast"])), says="non-unique")

    def with_limits(self, **watts):
        """Fast's built-in CPU limits, on a variant with two limits."""
        cp = ec_cpu_power()
        cp["limits"]["short"] = dict(LIMIT, label="PL2")
        cp["ec"]["registers"]["short"] = {"register": "mode"}
        v = variant(cpu_power=cp)
        v["ec"]["modes"]["fast"]["cpu_power"] = watts
        return family(v)

    def test_a_modes_cpu_limits_load(self):
        self.load(self.with_limits(sustained=45, short=65))

    def test_a_modes_cpu_limits_name_every_limit(self):
        self.rejected(self.with_limits(sustained=45),
                      says="names ['sustained'], but cpu_power has ['short', 'sustained']")

    def test_a_modes_cpu_limit_is_in_its_range(self):
        self.rejected(self.with_limits(sustained=45, short=200),
                      says="short: 200 W is outside 15-125 W")

    def test_a_modes_cpu_limit_isnt_below_an_earlier_one(self):
        self.rejected(self.with_limits(sustained=65, short=45),
                      says="short: 45 W is below sustained's 65 W")

    def test_a_modes_cpu_limits_need_cpu_power(self):
        v = variant()
        v["ec"]["modes"]["fast"]["cpu_power"] = {"sustained": 45}
        self.rejected(family(v), says="the variant has no cpu_power")


class Patches(Fixture):
    """Each section's patches: versions that overlap nothing else of the
    section, and only changes to what the section has."""

    def patched(self, *ec, bios=(), **changes):
        patches = {k: list(p) for k, p in (("ec", ec), ("bios", bios)) if p}
        return family(variant(patches=patches, **changes))

    def test_a_patch_loads(self):
        self.load(self.patched({"versions": ["1.02"], "registers": {"record": {"addr": 0x07E9}}}))

    def test_an_empty_patch_loads(self):
        self.load(self.patched({"versions": ["1.02"]}))

    def test_a_bios_patch_loads(self):
        self.load(self.patched(bios=[{"versions": ["B2", -1], "description": "Later."}]))

    def test_a_patch_has_versions(self):
        self.rejected(self.patched({"registers": {"record": {"addr": 0x07E9}}}),
                      says="'versions' is a required property")

    def test_a_patch_adds_nothing(self):
        self.rejected(self.patched({"versions": ["1.02"],
                                    "registers": {"new": {"addr": 0x0500, "access": "rw"}}}),
                      says="patches/ec/0/registers/new: not in the section")

    def test_a_patch_adds_no_nested_key(self):
        self.rejected(self.patched({"versions": ["1.02"],
                                    "registers": {"mode": {"fields": {"a": {"bit": 0}}}}}),
                      says="registers/mode/fields: not in the section")

    def test_a_patch_adds_no_field_of_the_other_section(self):
        self.rejected(self.patched({"versions": ["1.02"], "gpu_mode": {}}),
                      says="gpu_mode: not in the section")

    def test_a_patch_changes_no_identity(self):
        self.rejected(self.patched({"versions": ["1.02"], "name": "Rocket 1b"}),
                      says="patches/ec/0/name: not in the section")

    def test_a_patch_keeps_maps_maps(self):
        self.rejected(self.patched({"versions": ["1.02"], "registers": 5}),
                      says="a map in one and not the other")

    def test_a_patch_overlaps_not_its_section(self):
        self.rejected(self.patched({"versions": ["0.90", "1.00"]}),
                      says="patches/ec/0: versions 0.90 to 1.00 overlap the section's own (1.00)")

    def test_unbounded_overlaps_everything_on_its_side(self):
        self.rejected(self.patched({"versions": [-1, "1.01"]}),
                      says="versions any to 1.01 overlap the section's own")

    def test_two_patches_overlap_not(self):
        self.rejected(self.patched({"versions": ["1.02", "1.10"]}, {"versions": ["1.05", -1]}),
                      says="patches/ec/1: versions 1.05 to any overlap patch 0 (1.02 to 1.10)")

    def test_ec_and_bios_versions_are_apart(self):
        self.load(self.patched({"versions": ["B1"]}, bios=[{"versions": ["1.00"]}]))

    def test_versions_compare_as_versions(self):
        # As text "1.2" is above "1.10", so the range would hold nothing.
        self.load(self.patched({"versions": ["1.2", "1.10"]}))

    def test_a_backwards_range(self):
        self.rejected(self.patched({"versions": ["1.10", "1.2"]}),
                      says="patches/ec/0/versions: '1.10' is above '1.2'")

    def test_a_backwards_section(self):
        v = variant()
        v["ec"]["versions"] = ["2.0", "1.0"]
        self.rejected(family(v), says=f"variants/{R1}/ec/versions: '2.0' is above '1.0'")

    def test_the_patched_section_passes_the_schema(self):
        self.rejected(self.patched({"versions": ["1.02"],
                                    "registers": {"mode": {"access": "wo"}}}),
                      says="patches/ec/0 applied/registers/mode/access")

    def test_the_patched_variant_passes_the_rules(self):
        self.rejected(self.patched({"versions": ["1.02"],
                                    "registers": {"record": {"addr": 0x0751}}}),
                      says="patches/ec/0 applied/ec/registers: mode and record share address 0x0751")


class Resolve(Fixture):
    """Each section on its own firmware's version."""
    BASE = Firmware("1.00", "B1")

    def variant(self, **changes):
        return self.load(family(variant(**changes))).variants[f"acme/rocket/{R1}"]

    def test_base_firmware(self):
        r = loader.resolve(self.variant(), self.BASE)
        self.assertEqual((r.ec, r.bios, r.note), ("base", "base", None))
        self.assertEqual(r.status().status, "base")
        for section_only in ("patches", "versions", "ec", "bios"):
            self.assertNotIn(section_only, r.data)
        self.assertEqual(r.data["mode_cycle"], ["fast", "slow"])

    def test_an_ec_patch(self):
        v = self.variant(patches={"ec": [{"versions": ["1.02", -1],
                                          "registers": {"record": {"addr": 0x07E9}},
                                          "modes": {"fast": {"reads": [0x11]}}}]})
        r = loader.resolve(v, Firmware("1.10", "B1"))
        self.assertEqual((r.ec, r.bios, r.status().status), ("patch", "base", "patch"))
        # Maps merge one key at a time ...
        self.assertEqual(r.data["registers"]["record"],
                         {"addr": 0x07E9, "access": "ro", "fields": {"fast": {"bit": 4}}})
        # ... lists are replaced whole.
        self.assertEqual(r.data["modes"]["fast"]["reads"], [0x11])
        # The variant as written is untouched.
        self.assertEqual(v.data["ec"]["registers"]["record"]["addr"], 0x07E8)
        self.assertEqual(loader.resolve(v, self.BASE).data["registers"]["record"]["addr"], 0x07E8)

    def test_a_bios_patch(self):
        v = self.variant(patches={"bios": [{"versions": ["B2", "B4"]}]})
        r = loader.resolve(v, Firmware("1.00", "B3"))
        self.assertEqual((r.ec, r.bios), ("base", "patch"))

    def test_each_part_is_verified_on_its_own(self):
        r = loader.resolve(self.variant(), Firmware("1.00", "B9"))
        self.assertEqual((r.ec, r.bios, r.status().status), ("base", "unverified", "unverified"))
        self.assertEqual(r.data["registers"]["mode"]["addr"], 0x0751)
        self.assertIn("BIOS B9", r.note)
        self.assertIn("measured on BIOS B1", r.note)
        self.assertNotIn("EC", r.note)

    def test_unreadable_firmware_is_unverified(self):
        r = loader.resolve(self.variant(), None)
        self.assertEqual((r.ec, r.bios), ("unverified", "unverified"))
        self.assertIn("unreadable", r.note)

    def test_one_part_unreadable(self):
        r = loader.resolve(self.variant(), Firmware(None, "B1"))
        self.assertEqual((r.ec, r.bios), ("unverified", "base"))
        self.assertIn("EC unreadable", r.note)

    def test_a_refused_variant_has_no_data(self):
        v = self.load(family(refused())).variants[f"acme/rocket/{R1}"]
        with self.assertRaises(ValueError):
            loader.resolve(v, self.BASE)

    def test_firmware_from_dmi(self):
        self.assertEqual(loader.firmware_from_dmi({"ec_firmware_release": "1.50\n",
                                                   "bios_version": "N.1.39ELU10"}),
                         Firmware("1.50", "N.1.39ELU10"))
        self.assertEqual(loader.firmware_from_dmi({"bios_version": "N.1.39ELU10"}),
                         Firmware(None, "N.1.39ELU10"))
        self.assertIsNone(loader.firmware_from_dmi({"bios_version": " "}))


class Identify(Fixture):
    DMI = {"sys_vendor": "Acme", "product_name": "Rocket 1", "product_sku": "whatever"}

    def config(self, *extra):
        """VARIANT, then each of `extra` as models r2, r3..."""
        variants = [copy.deepcopy(VARIANT)]
        for i, v in enumerate(extra, 2):
            variants.append(dict(v, model=f"r{i}"))
        doc = family()
        doc["variants"] = variants
        return self.load(doc)

    def test_one_match(self):
        calls = []

        def read(chassis):
            calls.append(chassis)
            return {"project_id": 0x30}
        found = loader.identify(self.config(), self.DMI, read)
        self.assertEqual(found.variant.key, f"acme/rocket/{R1}")
        self.assertEqual(calls, ["uniwill"])

    def test_dmi_whitespace_is_trimmed(self):
        dmi = dict(self.DMI, sys_vendor="Acme\n")
        self.assertIsNotNone(loader.identify(self.config(), dmi,
                                             lambda c: {"project_id": 0x30}).variant)

    def test_every_dmi_field_must_match(self):
        dmi = dict(self.DMI, product_name="Rocket 2")
        found = loader.identify(self.config(), dmi, lambda c: {"project_id": 0x30})
        self.assertIsNone(found.variant)
        self.assertIn("no variant's DMI", found.why)
        self.assertTrue(found.checked)              # an answer: not supported

    def test_a_missing_dmi_field_matches_nothing(self):
        dmi = {"sys_vendor": "Acme"}
        self.assertIsNone(loader.identify(self.config(), dmi,
                                          lambda c: {"project_id": 0x30}).variant)

    def test_the_chassis_must_agree(self):
        found = loader.identify(self.config(), self.DMI, lambda c: {"project_id": 0x31})
        self.assertIsNone(found.variant)
        self.assertIn("readings don't match", found.why)
        self.assertTrue(found.checked)

    def test_an_unreadable_chassis_matches_nothing(self):
        for read in (lambda c: None, mock.Mock(side_effect=OSError("no acpi_call"))):
            found = loader.identify(self.config(), self.DMI, read)
            self.assertIsNone(found.variant)
            self.assertIn("couldn't be read", found.why)
            self.assertFalse(found.checked)         # a fault: try again

    def test_the_chassis_tells_twins_apart(self):
        twin = copy.deepcopy(VARIANT)
        twin["name"] = "Rocket 1 Intel"
        twin["match"]["chassis"]["project_id"] = 0x31
        config = self.config(twin)
        self.assertEqual(loader.identify(config, self.DMI,
                                         lambda c: {"project_id": 0x31}).variant.key,
                         "acme/rocket/r2-amd-ryzen_1-nvidia-rtx_1")

    def test_two_matches_is_none(self):
        twin = copy.deepcopy(VARIANT)
        twin["name"] = "Rocket 1 again"
        found = loader.identify(self.config(twin), self.DMI, lambda c: {"project_id": 0x30})
        self.assertIsNone(found.variant)
        self.assertIn("more than one variant", found.why)
        self.assertFalse(found.checked)

    def test_a_refused_variant_is_still_identified(self):
        doc = family(refused())
        found = loader.identify(self.load(doc), self.DMI, lambda c: {"project_id": 0x30})
        self.assertIsNotNone(found.variant.refused)


INTEL = {"model": "r1", "cpu_vendor": "intel", "cpu_models": ["ultra_9_275hx"],
         "gpu_vendor": "nvidia", "gpu_models": ["rtx_1"]}
R1_INTEL = "r1-intel-ultra_9_275hx-nvidia-rtx_1"
ROCKET_AMD = Silicon(cpu_vendor="amd", cpu_name="AMD Ryzen 1 Pro",
                     gpus=(Gpu("nvidia", "GeForce RTX 1"),))
ROCKET_INTEL = Silicon(cpu_vendor="intel", cpu_name="Intel(R) Core(TM) Ultra 9 275HX",
                       gpus=(Gpu("nvidia", "GeForce RTX 1"),))


class Variants(Fixture):
    """A list, each entry naming the CPU and GPU models that share its data,
    no machine fitting two."""

    def builds(self, *entries):
        doc = family()
        doc["variants"] += [copy.deepcopy(e) for e in entries]
        return doc

    def intel(self, **changes):
        """The Intel build of the Rocket 1: VARIANT's data, its own CPU."""
        return {**copy.deepcopy(VARIANT), **INTEL, **changes}

    def test_an_entry_needs_its_models(self):
        v = copy.deepcopy(VARIANT)
        del v["gpu_models"]
        self.rejected(family(v), says="variants/0: 'gpu_models' is a required property")

    def test_a_list_names_at_least_one(self):
        self.rejected(family(dict(VARIANT, cpu_models=[])), says="cpu_models")

    def test_one_with_another_cpu_is_another_variant(self):
        config = self.load(self.builds(self.intel()))
        self.assertEqual(sorted(config.variants),
                         [f"acme/rocket/{R1}", f"acme/rocket/{R1_INTEL}"])

    def test_the_key_names_the_first_models(self):
        doc = family(dict(VARIANT, cpu_models=["ryzen_1", "ryzen_2"],
                          gpu_models=["rtx_1", "rtx_2"]))
        self.assertEqual(list(self.load(doc).variants), [f"acme/rocket/{R1}"])

    def test_no_machine_fits_two(self):
        twin = dict(VARIANT, cpu_models=["ryzen_2", "ryzen_1"], name="Rocket 1 again")
        self.rejected(self.builds(twin), says=f"and variants/{R1} alike")

    def test_another_gpu_alone_is_no_overlap(self):
        other = dict(VARIANT, gpu_models=["rtx_2"])
        self.assertEqual(len(self.load(self.builds(other)).variants), 2)

    def test_every_listed_model_fits(self):
        doc = family(dict(VARIANT, cpu_models=["ryzen_2", "ryzen_1"]))
        dmi = {"sys_vendor": "Acme", "product_name": "Rocket 1"}
        found = loader.identify(self.load(doc), dmi, lambda c: {"project_id": 0x30}, ROCKET_AMD)
        self.assertEqual(found.variant.key, f"acme/rocket/{R1.replace('ryzen_1', 'ryzen_2')}")

    def test_the_cpu_and_gpu_tell_the_builds_apart(self):
        config = self.load(self.builds(self.intel()))
        dmi = {"sys_vendor": "Acme", "product_name": "Rocket 1"}
        read = lambda c: {"project_id": 0x30}                     # noqa: E731
        self.assertEqual(loader.identify(config, dmi, read, ROCKET_AMD).variant.key,
                         f"acme/rocket/{R1}")
        self.assertEqual(loader.identify(config, dmi, read, ROCKET_INTEL).variant.key,
                         f"acme/rocket/{R1_INTEL}")
        self.assertIn("more than one", loader.identify(config, dmi, read).why)

    def test_a_cpu_no_entry_has_is_said(self):
        other = Silicon(cpu_vendor="intel", cpu_name="Intel(R) Core(TM) i7-1165G7")
        found = loader.identify(self.load(), {"sys_vendor": "Acme", "product_name": "Rocket 1"},
                                lambda c: {"project_id": 0x30}, other)
        self.assertIsNone(found.variant)
        self.assertIn("i7-1165G7", found.why)


class MachineFiles(Fixture):
    """patches/brands/<brand>/<family>-<variant>.h, held to its variant."""

    GOOD = """// SPDX-License-Identifier: GPL-2.0-or-later
UNIWILL_MACHINE(acme_r1, "Acme Rocket 1",
\tMATCH(DMI_MATCH(DMI_SYS_VENDOR, "Acme"),
\t      DMI_EXACT_MATCH(DMI_PRODUCT_NAME, "Rocket 1")),
\tUNIWILL_FEATURE_FN_LOCK | /* the Fn+Esc latch */
\tUNIWILL_FEATURE_CPU_TEMP)
"""

    def machine(self, text=GOOD, name=f"rocket-{R1}.h"):
        path = os.path.join(self.root, "patches", "brands", "acme", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            fh.write(text)
        return path

    def test_the_file_and_its_flags_attach(self):
        path = self.machine()
        config = self.load()
        v = config.variants[f"acme/rocket/{R1}"]
        self.assertEqual(v.driver_file, path)
        self.assertEqual(v.driver_flags, {"fn_lock", "cpu_temp"})
        self.assertEqual(config.patches_dir, os.path.join(self.root, "patches"))

    def test_without_a_file_the_stock_driver_is_relied_on(self):
        v = self.load().variants[f"acme/rocket/{R1}"]
        self.assertIsNone(v.driver_file)
        self.assertIsNone(v.driver_flags)

    def test_a_file_naming_no_variant(self):
        self.machine(name="rocket-r2.h")
        self.rejected(says="patches/brands/acme/rocket-r2.h: names no variant")

    def test_a_chassis_without_a_driver(self):
        path = os.path.join(self.dir, "chassis", "uniwill.yaml")
        doc = loader.load_yaml(path)
        del doc["driver"]
        self.write("chassis/uniwill.yaml", doc)
        self.machine()
        self.rejected(says="chassis 'uniwill' declares no driver")

    def test_text_besides_the_call(self):
        self.machine(self.GOOD + "static int x;\n")
        self.rejected(says="not exactly one UNIWILL_MACHINE")

    def test_two_calls(self):
        self.machine(self.GOOD + self.GOOD)
        self.rejected(says="not exactly one UNIWILL_MACHINE")

    def test_something_else_in_match(self):
        self.machine(self.GOOD.replace('DMI_EXACT_MATCH(DMI_PRODUCT_NAME, "Rocket 1")',
                                       'DMI_MATCH(DMI_PRODUCT_NAME, x)'))
        self.rejected(says="MATCH(...) holds only")

    def test_a_flag_without_the_prefix(self):
        self.machine(self.GOOD.replace("UNIWILL_FEATURE_CPU_TEMP", "1 << 4"))
        self.rejected(says="flags must be UNIWILL_FEATURE_*")

    def test_a_flag_the_chassis_file_does_not_know(self):
        self.machine(self.GOOD.replace("CPU_TEMP", "WARP_DRIVE"))
        self.rejected(says="UNIWILL_FEATURE_WARP_DRIVE is not in the chassis")

    def test_a_dmi_field_the_variant_does_not_match(self):
        self.machine(self.GOOD.replace("DMI_SYS_VENDOR", "DMI_BOARD_NAME"))
        self.rejected(says="matches DMI board_name, which the variant's match.dmi doesn't have")

    def test_an_exact_match_the_variant_fails(self):
        self.machine(self.GOOD.replace('"Rocket 1")', '"Rocket")'))
        self.rejected(says="'Rocket 1', which is not 'Rocket'")

    def test_a_substring_match_the_variant_fails(self):
        self.machine(self.GOOD.replace('"Acme"', '"Acme Inc"'))
        self.rejected(says="'Acme', which doesn't contain 'Acme Inc'")

    def test_a_substring_match_binds(self):
        self.machine(self.GOOD.replace('"Acme"', '"Acm"'))
        self.load()

    def test_rw_on_a_register_a_flag_writes(self):
        regs = dict(VARIANT["ec"]["registers"], fn={"addr": 0x074E, "access": "rw"})
        self.machine()
        self.rejected(family(variant(registers=regs)),
                      says="registers/fn is rw, but 0x074E is written by the driver's fn_lock flag")

    def test_rw_on_a_register_the_driver_always_writes(self):
        regs = dict(VARIANT["ec"]["registers"], ap={"addr": 0x0740, "length": 2, "access": "rw"})
        self.machine()
        self.rejected(family(variant(registers=regs)),
                      says="registers/ap is rw, but 0x0741 is written by the driver, always")

    def test_ro_on_a_driver_register_is_fine(self):
        regs = dict(VARIANT["ec"]["registers"], fn={"addr": 0x074E, "access": "ro"},
                    ap={"addr": 0x0741, "access": "ro"})
        self.machine()
        self.load(family(variant(registers=regs)))

    def test_rw_on_a_register_another_flag_writes_is_fine(self):
        regs = dict(VARIANT["ec"]["registers"], limit={"addr": 0x07B9, "access": "rw"})
        self.machine()
        self.load(family(variant(registers=regs)))

    def test_rw_in_a_firmware_patch(self):
        regs = dict(VARIANT["ec"]["registers"], fn={"addr": 0x074E, "access": "ro"})
        patch = {"versions": ["1.02"], "registers": {"fn": {"access": "rw"}}}
        self.machine()
        self.rejected(family(variant(registers=regs, patches={"ec": [patch]})),
                      says="patches/ec/0 applied: registers/fn is rw")


class Merge(unittest.TestCase):
    def test_neither_side_changes(self):
        base = {"a": {"b": 1, "c": [1, 2]}}
        patch = {"a": {"c": [3]}}
        out = loader.merge(base, patch)
        self.assertEqual(out, {"a": {"b": 1, "c": [3]}})
        self.assertEqual(base, {"a": {"b": 1, "c": [1, 2]}})
        out["a"]["c"].append(4)
        self.assertEqual(patch, {"a": {"c": [3]}})


class MissingDependencies(unittest.TestCase):
    """The daemon must start without them; the machine is then unidentified."""

    def test_no_pyyaml(self):
        with mock.patch.dict(sys.modules, {"yaml": None}):
            with self.assertRaises(loader.ConfigError) as cm:
                loader.load()
        self.assertIn("PyYAML is not installed", str(cm.exception))

    def test_no_jsonschema(self):
        with mock.patch.dict(sys.modules, {"jsonschema": None}):
            with self.assertRaises(loader.ConfigError) as cm:
                loader.load()
        self.assertIn("jsonschema 4.18 or later is not installed", str(cm.exception))


if __name__ == "__main__":
    unittest.main()


KEYBOARD = {
    "controller": "ite8291",
    "usb": [{"vendor": 0x048D, "product": 0x600B}],
    "layout": {"function_row": {"matrix_row": 5, "columns": [0, 1, 2], "main": 3},
               "rows": [{"matrix_row": 4, "columns": [0, 1], "main": 2}]},
    "white_balance": [{"request": "#FFFFFF", "send": "#7DFFB9"}],
}
LIGHTBAR = {"controller": "ite8233", "usb": {"vendor": 0x048D, "product": 0x7001}}


class PeripheralConfig(Fixture):
    """The keyboard, light bar and panel profile: config/ to records."""

    def with_(self, **p):
        return family(variant(peripherals=copy.deepcopy(p)))

    def built(self, **p):
        config = self.load(self.with_(**p))
        v = config.variants[f"acme/rocket/{R1}"]
        return loader.peripherals(v, config.chassis[v.chassis])

    def test_none_declared_is_none_built(self):
        config = self.load()
        v = config.variants[f"acme/rocket/{R1}"]
        p = loader.peripherals(v, config.chassis[v.chassis])
        self.assertEqual((p.keyboard, p.lightbar, p.dock), (None, None, None))

    def test_the_keyboard_becomes_a_spec(self):
        kb = self.built(keyboard=KEYBOARD).keyboard
        self.assertEqual(str(kb.usb[0]), "048d:600b")
        self.assertEqual(kb.layout.function_row.columns, (0, 1, 2))
        self.assertEqual(kb.layout.rows[0].main, 2)
        self.assertEqual(kb.white_balance, {(255, 255, 255): (0x7D, 0xFF, 0xB9)})

    def test_the_light_bar_gets_its_adapter(self):
        bar = self.built(lightbar=LIGHTBAR).lightbar
        self.assertEqual(str(bar), "ITE 8233 (048d:7001)")

    def test_the_panel_profile_is_the_chassis(self):
        pp = self.built().panel
        self.assertTrue(pp.url.startswith("http"))
        self.assertTrue(pp.source)

    def test_an_unknown_keyboard_controller(self):
        self.rejected(self.with_(keyboard=dict(KEYBOARD, controller="ite9999")),
                      says="peripherals")

    def test_an_unknown_light_bar_controller(self):
        self.rejected(self.with_(lightbar=dict(LIGHTBAR, controller="ite9999")),
                      says="peripherals")

    def test_a_usb_id_out_of_range(self):
        self.rejected(self.with_(lightbar=dict(LIGHTBAR, usb={"vendor": 0x10000,
                                                              "product": 1})),
                      says="peripherals")

    def test_a_colour_not_written_as_hex(self):
        kb = copy.deepcopy(KEYBOARD)
        kb["white_balance"] = [{"request": "white", "send": "#7DFFB9"}]
        self.rejected(self.with_(keyboard=kb), says="peripherals")

    def test_a_light_bar_the_code_has_no_packet_variant_for(self):
        """The 8233's effect packet carries a per-product byte. A product
        nobody measured would be sent someone else's."""
        bar = dict(LIGHTBAR, usb={"vendor": 0x048D, "product": 0x7002})
        self.rejected(self.with_(lightbar=bar), says="peripherals/lightbar")


class DockConfig(Fixture):
    """A family's dock, checked by its brand's code in vendors/."""

    DOCK = {"cooling": {"id": "water", "label": "Water", "icon": "💧"},
            "ble": {"name": "CoolingSystem",
                    "tx": "6e400002-b5a3-f393-e0a9-e50e24dcca9e",
                    "rx": "6e400003-b5a3-f393-e0a9-e50e24dcca9e"},
            "pump_modes": [{"name": "low", "code": 2}, {"name": "medium", "code": 3}],
            "light": {"default": {"effect": "static", "color": "#00B8FF"},
                      "effects": [{"name": "static", "code": 0, "label": "Static"}]}}
    REL = "brands/eluktronics/rocket.yaml"

    def doc(self, dock):
        return family(brand="Eluktronics", dock=copy.deepcopy(dock))

    def test_it_loads_and_builds_the_brands_adapter(self):
        config = self.load(self.doc(self.DOCK), rel=self.REL)
        v = config.variants[f"eluktronics/rocket/{R1}"]
        d = loader.peripherals(v, config.chassis[v.chassis]).dock
        self.assertEqual(d.name, "CoolingSystem")
        self.assertEqual(d.pump_modes, ("low", "medium"))

    def test_a_characteristic_that_is_not_a_uuid(self):
        dock = copy.deepcopy(self.DOCK)
        dock["ble"]["tx"] = "6e400002"
        self.rejected(self.doc(dock), says="dock", rel=self.REL)

    def test_its_cooling_cant_be_air(self):
        dock = copy.deepcopy(self.DOCK)
        dock["cooling"]["id"] = "air"
        self.rejected(self.doc(dock), says="cooling", rel=self.REL)

    def test_the_brands_own_rule(self):
        dock = copy.deepcopy(self.DOCK)
        dock["pump_modes"] = [{"name": "low", "code": 2}]
        self.rejected(self.doc(dock), says="no 'medium'", rel=self.REL)

    def test_a_light_effect_can_t_be_called_system_or_off(self):
        for name in ("system", "off"):
            dock = copy.deepcopy(self.DOCK)
            dock["light"]["effects"].append({"name": name, "code": 9, "label": "X"})
            self.rejected(self.doc(dock), says="dock", rel=self.REL)

    def test_a_light_effect_needs_a_code_or_a_layer(self):
        dock = copy.deepcopy(self.DOCK)
        dock["light"]["effects"].append({"name": "spiral", "label": "Spiral"})
        self.rejected(self.doc(dock), says="dock", rel=self.REL)
        dock["light"]["effects"][-1]["layer"] = 4
        self.load(self.doc(dock), rel=self.REL)

    def test_a_brand_with_no_dock_code(self):
        """Acme's schema doesn't define a dock, so this is the schema's
        answer; the loader's own check covers a schema that does."""
        self.rejected(family(dock=copy.deepcopy(self.DOCK)), says="dock")


class Routes(Fixture):
    """The power and temperature blocks' rules past the schema."""

    def with_ec(self, **blocks):
        v = variant()
        v["ec"].update(blocks)
        return family(v)

    def test_an_ec_route_loads(self):
        self.load(self.with_ec(cpu_power=ec_cpu_power()))

    def test_the_route_names_every_limit(self):
        cp = ec_cpu_power()
        cp["limits"]["short"] = dict(LIMIT)
        self.rejected(self.with_ec(cpu_power=cp), says="names limits ['sustained']")

    def test_a_latch_field_the_register_lacks(self):
        cp = ec_cpu_power(latch={"register": "record", "field": "slow"})
        self.rejected(self.with_ec(cpu_power=cp), says="record has no field 'slow'")

    def test_a_register_the_variant_lacks(self):
        cp = ec_cpu_power(registers={"sustained": {"register": "pl1"}})
        self.rejected(self.with_ec(cpu_power=cp), says="no register 'pl1'")

    def test_a_range_the_wrong_way_round(self):
        cp = ec_cpu_power()
        cp["limits"]["sustained"]["min_w"] = 200
        self.rejected(self.with_ec(cpu_power=cp), says="min_w 200 is above max_w 125")

    def test_temp_limit_fields_are_the_registers(self):
        tl = {"via": "ec", "label": "Offset", "description": "d", "min_c": 1, "max_c": 63,
              "ec": {"register": "record", "offset": "fast", "enable": "on"}}
        self.rejected(self.with_ec(cpu_temp_limit=tl), says="record has no field 'on'")

    def test_mode_tables_name_every_fan(self):
        fc = {**FAN_CURVE, "mode_tables": {"fast": {"cpu": TABLE}}}
        self.rejected(self.with_ec(fan_curve=fc), says="the fans are ['cpu', 'gpu']")
