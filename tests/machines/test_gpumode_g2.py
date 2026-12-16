# SPDX-License-Identifier: MIT
"""The HYDROC-16 G2's GPU mode, through the engine: OemMagicVariable[0x62],
the AMD encoding, and the door.

The G2 class does the reading and writing (vendors/brands/eluktronics/
hydroc16/g2.py, from config/); hydroc.gpu.mode puts the operating system's
side around it. test_g2_recorded.py pins what was measured; this adds the
edges: the labels, a structure of the wrong size, a door that won't open,
a mode the BIOS can't undo, and how a pending reboot is told.

No firmware is touched: the machine is tests/machines/fake_machine.py's.
"""

import os
import tempfile
import unittest
from unittest import mock

from hydroc.gpu import mode as gm
from hydroc.core import machine
from tests.machines.fake_machine import OEM_GUID, FakeMachine

OEM = f"OemMagicVariable-{OEM_GUID}"
DOOR = f"OemMagicDoor-{OEM_GUID}"


class Fake(unittest.TestCase):

    def setUp(self):
        # Preflight and the bus are the operating system's, and this one's
        # are real: keep them out.
        for p in (mock.patch.object(gm, "preflight", return_value=[]),
                  mock.patch.object(gm, "topology", return_value=(True, True))):
            p.start()
            self.addCleanup(p.stop)

    def machine(self, byte=0x00, **kw) -> FakeMachine:
        machine.pin(None)
        self.addCleanup(machine.pin, machine.UNIDENTIFIED)
        m = FakeMachine(gpu_mode=byte, **kw).start()
        self.addCleanup(m.stop)
        return m

    def byte(self, m):
        return m.var(OEM)[1][0x62]


class ReadTest(Fake):

    def test_the_amd_encoding(self):
        for byte, mode in ((0x00, "dynamic"), (0x01, "dgpu"), (0x02, "igpu")):
            with self.subTest(byte=hex(byte)):
                m = self.machine(byte)
                self.assertEqual(gm.status()["mode"], mode)
                m.stop()

    def test_hybrid_is_named_as_the_vendor_names_it(self):
        self.machine(0x00)
        self.assertEqual(gm.status()["label"], "Hybrid")

    def test_the_g1_dynamic_byte_is_not_a_g2_mode(self):
        # 0x04 is Dynamic on the G1. Reading it as anything here would be a
        # guess.
        self.machine(0x04)
        st = gm.status()
        self.assertIsNone(st["mode"])
        self.assertIn("not one this build knows", st["error"])

    def test_a_wrong_length_is_refused(self):
        m = self.machine()
        m.put_var(OEM, bytes(179))
        st = gm.status()
        self.assertIsNone(st["mode"])
        self.assertIn("expected 180", st["error"])
        with self.assertRaises(gm.GpuModeError):
            gm.set_mode("dgpu", confirm=True)
        self.assertEqual(m.uefi_writes, [])

    def pending(self, byte, panel):
        m = self.machine(byte)
        with mock.patch.object(gm, "panel_vendor", return_value=panel):
            out = gm.status()["reboot_pending"]
        m.stop()
        return out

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


class WritePathTest(Fake):

    def test_back_to_hybrid_is_zero(self):
        m = self.machine(0x02)
        r = gm.set_mode("dynamic", confirm=True)
        self.assertEqual(self.byte(m), 0x00)
        self.assertEqual(r["was"], "igpu")

    def test_an_unchanged_mode_opens_no_door(self):
        m = self.machine(0x01)
        self.assertFalse(gm.set_mode("dgpu", confirm=True)["changed"])
        self.assertEqual(m.uefi_writes, [])

    def test_a_door_that_will_not_open_stops_the_write(self):
        m = self.machine(0x00)
        real = os.open

        def door_fails(path, flags, *a, **kw):
            if "OemMagicDoor" in str(path) and flags & (os.O_WRONLY | os.O_RDWR):
                raise PermissionError("EPERM")
            return real(path, flags, *a, **kw)
        with mock.patch.object(os, "open", door_fails):
            with self.assertRaises(gm.GpuModeError) as cm:
                gm.set_mode("dgpu", confirm=True)
        self.assertIn("nothing was written", str(cm.exception))
        self.assertEqual(self.byte(m), 0x00)

    def test_an_unknown_current_value_is_not_overwritten(self):
        m = self.machine(0x04)
        with self.assertRaises(gm.GpuModeError):
            gm.set_mode("dgpu", confirm=True)
        self.assertEqual(m.uefi_writes, [])

    def test_confirm_is_still_required(self):
        m = self.machine(0x00)
        with self.assertRaises(gm.GpuModeError):
            gm.set_mode("dgpu")
        self.assertEqual(m.uefi_writes, [])


class BiosReachableTest(Fake):
    """The G2 BIOS menu has Hybrid and dGPU-only. iGPU-only would be a mode
    the BIOS cannot set back, so it is shown when found but never written."""

    def ids(self):
        return [m["id"] for m in gm.status()["modes"]]

    def test_igpu_is_not_offered(self):
        self.machine(0x00)
        self.assertEqual(self.ids(), ["dynamic", "dgpu"])

    def test_igpu_set_elsewhere_is_shown_and_can_be_left(self):
        m = self.machine(0x02)
        self.assertEqual(gm.status()["mode"], "igpu")
        self.assertEqual(self.ids(), ["dynamic", "dgpu", "igpu"])
        self.assertTrue(gm.set_mode("dynamic", confirm=True)["changed"])
        self.assertEqual(self.byte(m), 0x00)


class TopologyTest(unittest.TestCase):
    """GPUs are found by vendor: the G2's Radeon is at 07:00.0 in Hybrid,
    an address that need not survive the mux removing a device."""

    def setUp(self):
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
        self.assertEqual(gm.topology("amd"), (True, True))

    def test_amd_audio_alone_is_not_an_igpu(self):
        self.dev("0000:01:00.0", "0x10de", "0x030000")
        self.dev("0000:06:00.1", "0x1002", "0x040300")
        self.assertEqual(gm.topology("amd"), (False, True))

    def test_the_radeon_at_another_address(self):
        self.dev("0000:01:00.0", "0x1002", "0x030000")
        self.assertEqual(gm.topology("amd"), (True, False))

    def test_without_a_named_vendor_any_other_gpu_is_the_igpu(self):
        self.dev("0000:00:02.0", "0x8086", "0x030000")
        self.assertEqual(gm.topology(), (True, False))
        self.dev("0000:01:00.0", "0x10de", "0x030000")
        self.assertEqual(gm.topology(), (True, True))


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


if __name__ == "__main__":
    unittest.main()
