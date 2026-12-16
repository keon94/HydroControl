# SPDX-License-Identifier: MIT
"""The ITE 8233 light bar's adapter (vendors/components/ite8233.py).

Found by the HID_ID in each hidraw node's uevent -- the hidraw index moves
with USB enumeration order, so a fixed /dev/hidrawN is wrong after a replug.
Driven against a fake /sys/class/hidraw and a recorded ioctl.
"""

import os
import shutil
import tempfile
import unittest
from unittest import mock

from vendors.components import ite8233
from vendors.models import UsbId

BAR = UsbId(0x048D, 0x7001)


class Fixture(unittest.TestCase):

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        self.sys = os.path.join(self.root, "hidraw")
        self.dev = os.path.join(self.root, "dev")
        os.makedirs(self.dev)
        self.sent = []

    def node(self, n, hid_id):
        d = os.path.join(self.sys, f"hidraw{n}", "device")
        os.makedirs(d)
        with open(os.path.join(d, "uevent"), "w") as fh:
            fh.write(f"DRIVER=hid-generic\nHID_ID={hid_id}\n")
        open(os.path.join(self.dev, f"hidraw{n}"), "w").close()

    def bar(self):
        return ite8233.Lightbar(BAR, hidraw=self.sys, dev=self.dev)

    def recording(self):
        def ioctl(_fd, req, buf, _mut):
            self.assertEqual(req, ite8233.HIDIOCSFEATURE_9)
            self.sent.append(bytes(buf)[1:])
        return mock.patch.object(ite8233.fcntl, "ioctl", side_effect=ioctl)


class Finding(Fixture):

    def test_found_by_hid_id_not_by_index(self):
        self.node(0, "0003:0000046D:0000C52B")
        self.node(2, "0003:0000048D:00007001")
        self.assertEqual(self.bar().find(), os.path.join(self.dev, "hidraw2"))

    def test_absent(self):
        self.node(0, "0003:0000046D:0000C52B")
        self.assertFalse(self.bar().present())

    def test_it_names_itself_by_its_usb_id(self):
        self.assertEqual(str(self.bar()), "ITE 8233 (048d:7001)")


class Packets(Fixture):

    def setUp(self):
        super().setUp()
        self.node(1, "0003:0000048D:00007001")

    def test_static_writes_the_colour_then_the_effect(self):
        with self.recording():
            self.assertEqual(self.bar().effect("static", rgb=(1, 2, 3)), "")
        self.assertEqual(self.sent[0][:6], bytes([0x14, 0x00, 0x01, 1, 2, 3]))
        effect = self.sent[-1]
        self.assertEqual(effect[:2], bytes([0x08, 0x22]))
        self.assertEqual(effect[7], 0, "save byte set: that writes flash")

    def test_zero_brightness_is_off(self):
        with self.recording():
            self.bar().effect("static", brightness=0)
        self.assertEqual([p[0] for p in self.sent], [0x12, 0x08, 0x08, 0x1A])

    def test_off_saves_nothing(self):
        with self.recording():
            self.assertEqual(self.bar().off(), "")
        self.assertTrue(all(p[7] == 0 for p in self.sent))

    def test_an_unknown_mode_sends_nothing(self):
        with self.recording():
            self.assertIn("unknown", self.bar().effect("disco"))
        self.assertEqual(self.sent, [])

    def test_every_mode_it_offers_sends(self):
        bar = self.bar()
        for mode in bar.modes():
            with self.recording():
                self.assertEqual(bar.effect(mode, rgb=(9, 9, 9)), "", mode)

    def test_a_missing_bar_is_an_answer_not_a_crash(self):
        shutil.rmtree(self.sys)
        self.assertIn("not found", self.bar().off())
