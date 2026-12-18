# SPDX-License-Identifier: MIT
"""vendors/: the protocol's capability rules, the registry, the Uniwill
package's own checks, the transport's guard, and detect().

The G2's class itself is tested in test_g2_class.py.
"""

import os
import unittest
from unittest import mock

from tests import REPO_ROOT
from tests.machines.fake_machine import FakeMachine, G1_KEY, G2_DMI, G2_KEY
from tests.machines.test_loader import FAN_CURVE, R1, TABLE, Fixture, family, refused, variant

ACME = f"acme/rocket/{R1}"
from vendors import loader, protocols
from vendors.compat import override
from vendors.models import ChargeMode, Gpu, Mode, Silicon, Toggle, VariantData
from vendors.brands.eluktronics.hydroc16.g1 import G1
from vendors.chassis.uniwill import ec as uw
from vendors.protocols import MachineProtocol


def _cls(caps=(), **methods):
    return type("Probe", (MachineProtocol,), {"CAPABILITIES": frozenset(caps), **methods})


def _impl(*_a, **_k):
    return None


MODES = {"modes": _impl, "current_mode": _impl, "apply_mode": _impl}


class Capabilities(unittest.TestCase):

    def test_a_declared_and_built_capability_passes(self):
        self.assertEqual(protocols.check_class(_cls({"modes"}, **MODES)), [])

    def test_declared_but_not_built(self):
        problems = protocols.check_class(_cls({"modes"}, modes=_impl))
        self.assertEqual(len(problems), 1)
        self.assertIn("current_mode, apply_mode", problems[0])

    def test_built_but_not_declared(self):
        problems = protocols.check_class(_cls((), **MODES))
        self.assertIn("without declaring 'modes'", problems[0])

    def test_an_unknown_capability(self):
        self.assertIn("not a capability", protocols.check_class(_cls({"turbo"}))[0])

    def test_what_isnt_built_raises_unsupported(self):
        m = _cls()(VariantData("a/b/c", "Probe", {}, {}))
        self.assertFalse(m.supports("modes"))
        with self.assertRaises(protocols.Unsupported):
            m.apply_mode("fast")
        with self.assertRaises(protocols.Unsupported):
            m.set_gpu_mode("dgpu")


class _Driver(protocols.DriverAdapter):
    """A driver that is bound or not, and offers what it's given."""

    def __init__(self, bound=True, offers=("toggles",)):
        super().__init__("probe-laptop")
        self._bound, self._offers = bound, set(offers)

    @override
    def bound(self):
        return self._bound

    @override
    def offers(self, capability):
        return self._bound and capability in self._offers

    @override
    def toggles(self):
        return [Toggle("fn_lock", "Fn lock")]

    @override
    def modes(self):
        return [Mode("driver", "Driver")]


class _ChargingDriver(_Driver):
    """A driver with charging modes, which report no limit of their own."""

    def __init__(self):
        super().__init__(offers=("toggles", "charge_modes"))

    @override
    def charge_modes(self):
        return [ChargeMode("balanced", "Balanced"), ChargeMode("long_haul", "Long haul")]


def _machine(cls, driver, data=None):
    return cls(VariantData("a/b/c", "Probe", {}, data or {}, driver=driver))


class Fallback(unittest.TestCase):
    """What the class leaves out, the driver may offer; else unsupported."""

    def test_the_class_first(self):
        m = _machine(_cls({"modes"}, modes=lambda self: "class", current_mode=_impl,
                          apply_mode=_impl), _Driver(offers=("modes",)))
        self.assertEqual(m.source("modes"), "config")
        self.assertEqual(m.modes(), "class")
        self.assertIsNone(m.unavailable("modes"))

    def test_then_the_driver(self):
        m = _machine(_cls(), _Driver())
        self.assertTrue(m.supports("toggles"))
        self.assertEqual(m.source("toggles"), "driver")
        self.assertEqual([t.id for t in m.toggles()], ["fn_lock"])

    def test_the_driver_unbound(self):
        m = _machine(_cls(), _Driver(bound=False))
        self.assertIsNone(m.source("toggles"))
        self.assertIn("needs the probe-laptop driver, which isn't bound",
                      m.unavailable("toggles"))
        with self.assertRaises(protocols.Unsupported) as cm:
            m.toggles()
        self.assertIn("Probe, toggles: needs the probe-laptop driver", str(cm.exception))

    def test_bound_without_it(self):
        m = _machine(_cls(), _Driver(offers=()))
        self.assertIn("doesn't offer toggles", m.unavailable("toggles"))
        with self.assertRaises(protocols.Unsupported):
            m.toggles()

    def test_no_driver(self):
        m = _machine(_cls(), None)
        self.assertIsNone(m.source("toggles"))
        self.assertEqual(m.unavailable("toggles"), "Probe has no toggles capability")

    def test_not_a_capability(self):
        m = _machine(_cls(), _Driver(offers=("turbo",)))
        self.assertIsNone(m.source("turbo"))
        self.assertEqual(m.unavailable("turbo"), "Probe has no turbo capability")

    def test_the_driver_answers_live(self):
        d = _Driver(bound=False)
        m = _machine(_cls(), d)
        self.assertFalse(m.supports("toggles"))
        d._bound = True
        self.assertTrue(m.supports("toggles"))

    def test_withheld_where_the_firmware_ignores_it(self):
        m = _machine(_cls(), _ChargingDriver(),
                     {"withheld": {"charge_modes": "Every mode charges to full."}})
        self.assertIsNone(m.source("charge_modes"))
        self.assertEqual(m.unavailable("charge_modes"), "Every mode charges to full.")
        with self.assertRaises(protocols.Unsupported) as cm:
            m.charge_modes()
        self.assertIn("Every mode charges to full.", str(cm.exception))
        self.assertEqual(m.source("toggles"), "driver")    # only what's listed

    def test_charge_limits_from_config(self):
        m = _machine(_cls(), _ChargingDriver(), {"charge_limits": {"balanced": 80}})
        self.assertEqual({c.id: c.limit_pct for c in m.charge_modes()},
                         {"balanced": 80, "long_haul": None})

    def test_class_checks_are_unchanged_by_the_fallback(self):
        self.assertEqual(protocols.check_class(_cls()), [])
        problems = protocols.check_class(_cls((), toggles=_impl))
        self.assertIn("without declaring 'toggles'", problems[0])


class Registry(unittest.TestCase):

    def setUp(self):
        saved = dict(protocols._REGISTRY)
        self.addCleanup(lambda: (protocols._REGISTRY.clear(),
                                 protocols._REGISTRY.update(saved)))

    def test_a_key_registers_once(self):
        protocols.variant(ACME)(_cls())
        with self.assertRaises(ValueError):
            protocols.variant(ACME)(_cls())

    def test_only_machine_classes(self):
        with self.assertRaises(TypeError):
            protocols.variant(ACME)(object)

    def test_the_real_tree_imports_and_matches_config(self):
        self.assertEqual(loader.import_vendors(), [])
        self.assertEqual(loader.class_problems(loader.load()), [])
        self.assertIn(G2_KEY, protocols.registered())
        self.assertIn(G1_KEY, protocols.registered())


class ClassChecks(Fixture):

    def test_a_variant_not_refused_needs_a_class(self):
        problems = loader.class_problems(self.load(), {})
        self.assertIn(f"no class registers @variant({ACME!r})", problems[0])

    def test_a_class_needs_a_variant(self):
        problems = loader.class_problems(self.load(), {ACME: _cls(),
                                                       "acme/rocket/r9": _cls()})
        self.assertEqual(len(problems), 1)
        self.assertIn("names no variant", problems[0])

    def test_a_refused_variant_gets_no_class(self):
        problems = loader.class_problems(self.load(family(refused())), {ACME: _cls()})
        self.assertIn("is a refused variant", problems[0])

    def test_a_class_is_held_to_its_capabilities(self):
        problems = loader.class_problems(self.load(),
                                         {ACME: _cls({"modes"})})
        self.assertIn("doesn't implement", problems[0])


class UniwillChecks(Fixture):
    """What the Uniwill package checks past its schema."""

    GPU = {"variables": [{"name": "V", "guid": "9f33f85c-13ca-4fd1-9c4a-96217722c593",
                          "offset": 0, "size": 4}],
           "recovery": "Use the BIOS.",
           "modes": {"dynamic": {"value": 0, "label": "Hybrid", "note": "Both."},
                     "dgpu": {"value": 1, "label": "dGPU", "note": "One."}}}

    def test_gpu_modes_with_distinct_bytes_load(self):
        self.load(family(variant(gpu_mode=self.GPU)))

    def test_one_gpu_mode_per_byte(self):
        g = {**self.GPU, "modes": {**self.GPU["modes"],
                                   "igpu": {"value": 1, "label": "iGPU", "note": "Other."}}}
        self.rejected(family(variant(gpu_mode=g)), says="0x01 is already dgpu")

    def test_fan_curves_name_modes(self):
        fc = {**FAN_CURVE, "mode_tables": {"turbo": {"cpu": TABLE, "gpu": TABLE}}}
        self.rejected(family(variant(fan_curve=fc)), says="mode_tables/turbo: not one of modes")

    def test_a_patch_is_checked_too(self):
        v = variant(gpu_mode=self.GPU)
        v["patches"] = {"bios": [{"versions": ["B2"],
                                  "gpu_mode": {"modes": {"dynamic": {"value": 1}}}}]}
        self.rejected(family(v), says="patches/bios/0 applied/gpu_mode/modes/dgpu")


class TransportGuard(unittest.TestCase):

    def setUp(self):
        self.m = FakeMachine().start()
        self.addCleanup(self.m.stop)

    def test_a_transport_is_read_only_by_default(self):
        t = uw.Transport()
        self.assertEqual(t.read(0x0740), 0x1A)
        with self.assertRaises(uw.ECWriteRejected):
            t.write(0x0751, 0x20)
        self.assertEqual(self.m.ec_writes, [])

    def test_it_writes_its_allow_list_only(self):
        t = uw.Transport(writable=frozenset({0x0751}))
        t.write_verify(0x0751, 0x20)
        with self.assertRaises(uw.ECWriteRejected):
            t.write(0x0786, 0x80)
        self.assertEqual(self.m.ec_writes, [(0x0751, 0x20)])

    def test_from_chassis(self):
        chassis = loader.load().chassis["uniwill"]
        t = uw.Transport.from_chassis(chassis)
        self.assertEqual((t.path, t.read_method, t.write_method, t.gap_s),
                         ("/proc/acpi/call", r"\_SB.INOU.ECRR", r"\_SB.INOU.ECRW", 0.006))


class NamedRegisters(unittest.TestCase):

    REGS = {
        "mode": {"addr": 0x0751, "access": "rw"},
        "record": {"addr": 0x07E8, "access": "ro",
                   "fields": {"beast": {"bit": 4}, "office": {"bit": 7},
                              "low": {"bit": 0, "width": 3}}},
        "cycles": {"addr": 0x04A6, "width": 2, "endian": "little", "access": "ro"},
        "table": {"addr": 0x0F00, "length": 4, "access": "rw"},
    }

    def setUp(self):
        self.m = FakeMachine(regs={0x07E8: 0x9D, 0x04A6: 0x34, 0x04A7: 0x12,
                                   0x0F00: 1, 0x0F01: 2, 0x0F02: 3, 0x0F03: 4}).start()
        self.addCleanup(self.m.stop)
        self.ec = uw.EC(loader.load().chassis["uniwill"], self.REGS)

    def test_reads(self):
        self.assertEqual(self.ec.read("record"), 0x9D)
        self.assertEqual(self.ec.read("cycles"), 0x1234)
        self.assertEqual(self.ec.read("table"), bytes([1, 2, 3, 4]))

    def test_fields(self):
        self.assertEqual(self.ec.mask("record", "beast", "office"), 0x90)
        self.assertEqual(self.ec.mask("record", "low"), 0x07)
        self.assertEqual(self.ec.field("record", "low"), 0x05)
        with self.assertRaises(KeyError):
            self.ec.mask("record", "turbo")

    def test_only_rw_names_are_written(self):
        self.ec.write("mode", 0x20)
        with self.assertRaises(uw.ECWriteRejected):
            self.ec.write("record", 0x00)
        with self.assertRaises(KeyError):
            self.ec.write("tcc_offset", 0x80)
        self.assertEqual(self.m.ec_writes, [(0x0751, 0x20)])

    def test_tables_are_not_written_yet(self):
        with self.assertRaises(uw.ECWriteRejected):
            self.ec.write("table", 0)
        self.assertEqual(self.m.ec_writes, [])

    def test_the_transport_allows_the_rw_bytes_and_no_others(self):
        self.assertEqual(self.ec.transport.writable,
                         frozenset({0x0751, 0x0F00, 0x0F01, 0x0F02, 0x0F03}))
        with self.assertRaises(uw.ECWriteRejected):
            self.ec.transport.write(0x07E8, 0)

    def test_wait_for(self):
        self.assertIsNone(self.ec.wait_for("record", 0x90, 0x90, 0))
        self.assertEqual(self.ec.wait_for("record", 0x90, 0x10, 0), 0x9D)


class Detect(unittest.TestCase):
    """detect() on the real config/, with the machine faked at the OS."""

    def machine(self, **kw):
        m = FakeMachine(**kw).start()
        self.addCleanup(m.stop)
        return m

    def test_a_g2(self):
        self.machine()
        d = loader.detect()
        self.assertEqual((d.name, d.error), ("HYDROC-16 G2", None))
        self.assertEqual(d.machine.firmware.status, "base")
        self.assertEqual(type(d.machine).KEY, G2_KEY)

    def test_other_firmware_is_unverified_but_identified(self):
        self.machine(dmi={**G2_DMI, "ec_firmware_release": "1.51"})
        d = loader.detect()
        self.assertEqual(d.machine.firmware.status, "unverified")
        self.assertIn("EC 1.51", d.machine.firmware.note)

    def test_a_g1_is_recognised_and_built(self):
        g1 = Silicon(cpu_vendor="intel", cpu_name="13th Gen Intel(R) Core(TM) i9-14900HX",
                     gpus=(Gpu("nvidia", "AD103M / GN21-X11 [GeForce RTX 4090 Laptop GPU]"),))
        self.machine(regs={0x0740: 0x19}, hardware=g1,
                     dmi={"sys_vendor": "ELUKTRONICS", "product_sku": "HYDROC-16 G1"})
        d = loader.detect()
        self.assertEqual(type(d.machine).KEY, G1_KEY, d.why + (d.error or ""))
        self.assertEqual(d.name, "HYDROC-16 G1")
        self.assertIn("no G1 left", d.variant.untested)

    def test_dmi_and_ec_disagreeing(self):
        self.machine(regs={0x0740: 0x19})
        d = loader.detect()
        self.assertIsNone(d.machine)
        self.assertIn("don't match", d.why)

    def test_an_unreadable_ec_identifies_nothing(self):
        self.machine()
        with mock.patch("os.geteuid", return_value=1000):
            d = loader.detect()
        self.assertIsNone(d.machine)
        self.assertIn("couldn't be read", d.why)
        self.assertFalse(d.checked)

    def test_a_broken_config_is_read_only_with_the_reason(self):
        self.machine()
        d = loader.detect(config_dir=os.path.join(REPO_ROOT, "no-such-config"))
        self.assertIsNone(d.machine)
        self.assertIn("config/ is broken", d.why)
        self.assertTrue(d.error)
        self.assertFalse(d.checked)

    def test_a_broken_class_is_read_only_with_the_reason(self):
        self.machine()
        d = loader.detect(classes={G2_KEY: _cls({"modes"}),
                                   G1_KEY: G1})
        self.assertIsNone(d.machine)
        self.assertIn("doesn't implement", d.error)

    def test_a_class_that_fails_to_build(self):
        self.machine()

        def boom(self, data):
            raise KeyError("registers")
        d = loader.detect(classes={G2_KEY: _cls(__init__=boom),
                                   G1_KEY: G1})
        self.assertIsNone(d.machine)
        self.assertIn("could not be built", d.why)


if __name__ == "__main__":
    unittest.main()
