# SPDX-License-Identifier: MIT
"""The HYDROC-16 G2's GPU mode: OemMagicVariable[0x62], AMD encoding, a door.

Reading is enabled. Writing is not -- model.G2 lacks "gpu_mode" until a
switch has been captured on one -- but the write path is exercised here with
a model that has it, so that enabling it is a one-word change to code that
is already pinned: the door written 0x01 first, never created, and the mode
never written past a door that would not open.

No firmware is touched: the variable directory is a temp dir.
"""

import dataclasses
import os
import tempfile
import unittest
from unittest import mock

from hydroc import gpumode as gm
from hydroc import model

OEM = "OemMagicVariable-9f33f85c-13ca-4fd1-9c4a-96217722c593"
DOOR = "OemMagicDoor-9f33f85c-13ca-4fd1-9c4a-96217722c593"
UW = "UniWillVariable-9f33f85c-13ca-4fd1-9c4a-96217722c593"

# The G2 with switching withdrawn: the gate itself must keep working.
G2_READ_ONLY = dataclasses.replace(model.G2, features=frozenset())


class Fake(unittest.TestCase):

    MODEL = model.G2

    def setUp(self):
        model.pin(self.MODEL)
        self.addCleanup(model.pin, model.G1)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        for target, value in ((gm, "EFIVARS"),):
            p = mock.patch.object(target, value, self.tmp.name)
            p.start()
            self.addCleanup(p.stop)
        for p in (mock.patch.object(gm.subprocess, "run", return_value=None),
                  mock.patch.object(gm, "preflight", return_value=[]),
                  mock.patch.object(gm, "topology",
                                    return_value=(True, True))):
            p.start()
            self.addCleanup(p.stop)
        self.writes = []
        real = gm._write

        def spy(name, attrs, data):
            self.writes.append((name.split("-")[0], bytes(data)))
            return real(name, attrs, data)
        p = mock.patch.object(gm, "_write", side_effect=spy)
        p.start()
        self.addCleanup(p.stop)

    def put(self, name, data, attrs=7):
        with open(os.path.join(self.tmp.name, name), "wb") as fh:
            fh.write(attrs.to_bytes(4, "little") + bytes(data))

    def oem(self, byte=0x00, length=180, door=True):
        data = bytearray(length)
        if 0x62 < length:
            data[0x62] = byte
        data[0x6E] = 0x5A                 # a neighbour that must survive
        self.put(OEM, data)
        if door:
            self.put(DOOR, b"\x01")

    def byte(self):
        with open(os.path.join(self.tmp.name, OEM), "rb") as fh:
            raw = fh.read()[4:]
        return raw[0x62], raw


class ReadTest(Fake):

    def test_the_amd_encoding(self):
        for byte, mode in ((0x00, "dynamic"), (0x01, "dgpu"), (0x02, "igpu")):
            self.oem(byte)
            st = gm.status()
            self.assertEqual(st["mode"], mode, hex(byte))
            self.assertEqual(st["layout"], "oem_magic")

    def test_hybrid_is_named_as_the_vendor_names_it(self):
        self.oem(0x00)
        self.assertEqual(gm.status()["label"], "Hybrid")

    def test_the_g1_dynamic_byte_is_not_a_g2_mode(self):
        # 0x04 is Dynamic on the G1. Reading it as anything here would be a
        # guess.
        self.oem(0x04)
        st = gm.status()
        self.assertIsNone(st["mode"])
        self.assertIn("0x04", st["error"])

    def test_the_g1_variable_alone_is_not_supported_on_a_g2(self):
        self.put(UW, bytearray(180))
        self.assertFalse(gm.status()["supported"])

    def test_a_wrong_length_is_refused(self):
        self.oem(0x00, length=179)
        st = gm.status()
        self.assertIsNone(st["mode"])
        self.assertIn("expected 180", st["error"])

    def pending(self, byte, panel):
        self.oem(byte)
        with mock.patch.object(gm, "panel_vendor", return_value=panel):
            return gm.status()["reboot_pending"]

    def test_the_panel_owner_decides_not_the_bus(self):
        # Both GPUs are on the bus in Hybrid and in dGPU-only (measured), so
        # only the panel's owner says which one the machine booted in.
        self.assertIs(self.pending(0x00, "amd"), False)
        self.assertIs(self.pending(0x01, "nvidia"), False)
        self.assertIs(self.pending(0x02, "amd"), False)

    def test_written_but_not_rebooted(self):
        self.assertIs(self.pending(0x01, "amd"), True)
        self.assertIs(self.pending(0x00, "nvidia"), True)

    def test_no_panel_reading_makes_no_claim(self):
        self.assertIsNone(self.pending(0x01, None))

    def test_the_shipped_g2_can_switch(self):
        self.oem(0x00)
        st = gm.status()
        self.assertTrue(st["writable"])
        self.assertNotIn("why_read_only", st)


class ReadOnlyTest(Fake):

    MODEL = G2_READ_ONLY

    def test_it_says_it_is_read_only_and_why(self):
        self.oem(0x00)
        st = gm.status()
        self.assertFalse(st["writable"])
        self.assertIn("HYDROC-16 G2", st["why_read_only"])

    def test_set_mode_writes_nothing_without_the_feature(self):
        self.oem(0x00)
        with self.assertRaises(gm.GpuModeError) as cm:
            gm.set_mode("dgpu", confirm=True)
        self.assertIn("not yet verified", str(cm.exception))
        self.assertEqual(self.writes, [])
        self.assertEqual(self.byte()[0], 0x00)


class WritePathTest(Fake):
    """The G2 as shipped: door, then the NVRAM byte -- and never the EC."""

    MODEL = model.G2

    def test_no_ec_write(self):
        from hydroc import ec
        self.oem(0x00)
        with mock.patch.object(ec.EC, "write",
                               side_effect=AssertionError("EC written")), \
             mock.patch.object(ec.EC, "_call",
                               side_effect=AssertionError("EC called")):
            self.assertTrue(gm.set_mode("dgpu", confirm=True)["changed"])

    def test_the_door_then_the_variable(self):
        self.oem(0x00)
        r = gm.set_mode("dgpu", confirm=True)
        self.assertTrue(r["changed"])
        self.assertEqual([w[0] for w in self.writes],
                         ["OemMagicDoor", "OemMagicVariable"])
        self.assertEqual(self.writes[0][1], b"\x01")
        byte, raw = self.byte()
        self.assertEqual(byte, 0x01)
        self.assertEqual(raw[0x6E], 0x5A)          # read-modify-write
        self.assertEqual(len(raw), 180)

    def test_back_to_hybrid_is_zero(self):
        self.oem(0x02)
        r = gm.set_mode("dynamic", confirm=True)
        self.assertEqual(self.byte()[0], 0x00)
        self.assertEqual(r["was"], "igpu")

    def test_an_unchanged_mode_opens_no_door(self):
        self.oem(0x01)
        r = gm.set_mode("dgpu", confirm=True)
        self.assertFalse(r["changed"])
        self.assertEqual(self.writes, [])

    def test_a_missing_door_is_never_created(self):
        self.oem(0x00, door=False)
        with self.assertRaises(gm.GpuModeError) as cm:
            gm.set_mode("dgpu", confirm=True)
        self.assertIn("OemMagicDoor", str(cm.exception))
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, DOOR)))
        self.assertEqual(self.writes, [])

    def test_a_door_that_will_not_open_stops_the_write(self):
        self.oem(0x00)
        real = gm._write.side_effect

        def door_fails(name, attrs, data):
            if name.startswith("OemMagicDoor"):
                raise PermissionError("EPERM")
            return real(name, attrs, data)
        gm._write.side_effect = door_fails
        with self.assertRaises(gm.GpuModeError) as cm:
            gm.set_mode("dgpu", confirm=True)
        self.assertIn("nothing was written", str(cm.exception))
        self.assertEqual(self.byte()[0], 0x00)

    def test_an_unknown_current_value_is_not_overwritten(self):
        self.oem(0x04)
        with self.assertRaises(gm.GpuModeError):
            gm.set_mode("dgpu", confirm=True)
        self.assertEqual(self.writes, [])

    def test_confirm_is_still_required(self):
        self.oem(0x00)
        with self.assertRaises(gm.GpuModeError):
            gm.set_mode("dgpu")
        self.assertEqual(self.writes, [])


class BiosReachableTest(Fake):
    """The G2 BIOS menu has Hybrid and dGPU-only. iGPU-only would be a mode
    the BIOS cannot set back, so it is shown when found but never written."""

    MODEL = model.G2

    def ids(self):
        return [m["id"] for m in gm.status()["modes"]]

    def test_igpu_is_not_offered(self):
        self.oem(0x00)
        self.assertEqual(self.ids(), ["dynamic", "dgpu"])

    def test_igpu_is_refused_and_nothing_written(self):
        self.oem(0x00)
        with self.assertRaises(gm.GpuModeError) as cm:
            gm.set_mode("igpu", confirm=True, acknowledge_risks=True)
        self.assertIn("BIOS", str(cm.exception))
        self.assertEqual(self.writes, [])
        self.assertEqual(self.byte()[0], 0x00)

    def test_igpu_set_elsewhere_is_shown_and_can_be_left(self):
        self.oem(0x02)
        st = gm.status()
        self.assertEqual(st["mode"], "igpu")
        self.assertEqual(self.ids(), ["dynamic", "dgpu", "igpu"])
        self.assertTrue(gm.set_mode("dynamic", confirm=True)["changed"])
        self.assertEqual(self.byte()[0], 0x00)

    def test_the_g1_still_offers_all_three(self):
        self.assertIsNone(gm.G1.writable_modes)
        self.assertTrue(all(gm.G1.may_write(k) for k in gm.G1.modes))


class UnknownModelTest(Fake):

    MODEL = model.UNKNOWN

    def test_no_layout_no_reading(self):
        self.oem(0x00)
        self.put(UW, bytearray(180))
        self.assertFalse(gm.status()["supported"])


class TopologyTest(unittest.TestCase):
    """The G2 finds its GPUs by vendor: the Radeon is at 07:00.0 in Hybrid,
    an address that need not survive the mux removing a device."""

    def setUp(self):
        model.pin(model.G2)
        self.addCleanup(model.pin, model.G1)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        p = mock.patch.object(gm, "PCI", self.tmp.name)
        p.start()
        self.addCleanup(p.stop)

    def dev(self, addr, vendor, cls):
        d = os.path.join(self.tmp.name, addr)
        os.makedirs(d)
        for f, v in (("vendor", vendor), ("class", cls)):
            with open(os.path.join(d, f), "w") as fh:
                fh.write(v + "\n")

    def test_hybrid_as_measured(self):
        self.dev("0000:01:00.0", "0x10de", "0x030000")
        self.dev("0000:07:00.0", "0x1002", "0x030000")
        self.dev("0000:07:00.1", "0x1002", "0x040300")   # HDMI audio
        self.assertEqual(gm.topology(), (True, True))

    def test_amd_audio_alone_is_not_an_igpu(self):
        self.dev("0000:01:00.0", "0x10de", "0x030000")
        self.dev("0000:06:00.1", "0x1002", "0x040300")
        self.assertEqual(gm.topology(), (False, True))

    def test_the_radeon_at_another_address(self):
        self.dev("0000:01:00.0", "0x1002", "0x030000")
        self.assertEqual(gm.topology(), (True, False))


if __name__ == "__main__":
    unittest.main()


class PanelTest(unittest.TestCase):
    """The eDP connector that reports connected, traced to its PCI vendor:
    connector -> device (the DRM card) -> device (the GPU)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        p = mock.patch.object(gm, "DRM", self.tmp.name)
        p.start()
        self.addCleanup(p.stop)

    def conn(self, card, name, vendor, status):
        gpu = os.path.join(self.tmp.name, "pci", card)
        os.makedirs(os.path.join(gpu, "drm", card), exist_ok=True)
        with open(os.path.join(gpu, "vendor"), "w") as fh:
            fh.write(vendor + "\n")
        link = os.path.join(gpu, "drm", card, "device")
        if not os.path.lexists(link):
            os.symlink(gpu, link)
        c = os.path.join(self.tmp.name, f"{card}-{name}")
        os.makedirs(c)
        os.symlink(os.path.join(gpu, "drm", card), os.path.join(c, "device"))
        with open(os.path.join(c, "status"), "w") as fh:
            fh.write(status + "\n")

    def test_dgpu_only_as_measured(self):
        self.conn("card1", "eDP-1", "0x1002", "disconnected")
        self.conn("card1", "DP-3", "0x1002", "connected")      # external
        self.conn("card2", "eDP-2", "0x10de", "connected")
        self.assertEqual(gm.panel_vendor(), "nvidia")

    def test_hybrid(self):
        self.conn("card1", "eDP-1", "0x1002", "connected")
        self.conn("card2", "eDP-2", "0x10de", "disconnected")
        self.assertEqual(gm.panel_vendor(), "amd")

    def test_nothing_connected_is_unknown(self):
        self.conn("card1", "eDP-1", "0x1002", "disconnected")
        self.assertIsNone(gm.panel_vendor())
