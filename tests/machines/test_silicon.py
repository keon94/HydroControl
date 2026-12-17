# SPDX-License-Identifier: MIT
"""vendors.silicon: the CPU and GPUs read from /proc and sysfs, and which
variants they fit, so an Intel and an AMD build of one model are told apart."""

import os
import tempfile
import unittest

from vendors import silicon
from vendors.models import Gpu, Silicon

G2 = {"cpu_vendor": "amd", "cpu_models": ["ryzen_9955hx3d"],
      "gpu_vendor": "nvidia", "gpu_models": ["rtx_5090"]}
PCI_IDS = """\
# comment
10de  NVIDIA Corporation
# a comment inside the vendor
\t2c18  GB203M / GN22 [GeForce RTX 5090 Max-Q / Mobile]
\t\t1234 5678  a subsystem
1002  Advanced Micro Devices, Inc. [AMD/ATI]
\t13c0  Granite Ridge [Radeon 610M]
"""


def g2(**changes) -> Silicon:
    base = dict(cpu_vendor="amd", cpu_name="AMD Ryzen 9 9955HX3D 16-Core Processor",
                gpus=(Gpu("nvidia", "GB203M / GN22 [GeForce RTX 5090 Max-Q / Mobile]"),
                      Gpu("amd", "Granite Ridge [Radeon 610M]")))
    return Silicon(**{**base, **changes})


class Read(unittest.TestCase):

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.write("proc/cpuinfo", "processor\t: 0\nvendor_id\t: AuthenticAMD\n"
                   "model name\t: AMD Ryzen 9 9955HX3D 16-Core Processor\n")
        self.write("usr/share/hwdata/pci.ids", PCI_IDS)
        self.device("0000:01:00.0", "0x030000", "0x10de", "0x2c18")
        self.device("0000:07:00.0", "0x030000", "0x1002", "0x13c0")
        self.device("0000:00:01.0", "0x060000", "0x1022", "0x14da")   # a bridge

    def write(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def device(self, name, cls, vendor, device):
        for attr, value in (("class", cls), ("vendor", vendor), ("device", device)):
            self.write(f"sys/bus/pci/devices/{name}/{attr}", value + "\n")

    def test_the_cpu_and_the_display_controllers(self):
        self.assertEqual(silicon.read(self.root), g2())

    def test_without_a_pci_id_list_the_gpus_have_no_names(self):
        os.remove(os.path.join(self.root, "usr/share/hwdata/pci.ids"))
        self.assertEqual(silicon.read(self.root).gpus,
                         (Gpu("nvidia"), Gpu("amd")))

    def test_nothing_readable_is_nothing_known(self):
        self.assertEqual(silicon.read(tempfile.mkdtemp()), Silicon())


class Fits(unittest.TestCase):

    def test_the_g2(self):
        self.assertTrue(silicon.fits(g2(), G2))

    def test_another_cpu_maker(self):
        self.assertFalse(silicon.fits(g2(), dict(G2, cpu_vendor="intel")))

    def test_another_cpu_model(self):
        self.assertFalse(silicon.fits(g2(), dict(G2, cpu_models=["ryzen_9955hx"])))

    def test_each_word_of_the_model_must_be_a_word_of_the_name(self):
        self.assertTrue(silicon.fits(g2(), dict(G2, cpu_models=["ryzen_9_9955hx3d"])))
        self.assertFalse(silicon.fits(g2(), dict(G2, cpu_models=["9955hx"])))

    def test_another_gpu(self):
        self.assertFalse(silicon.fits(g2(), dict(G2, gpu_models=["rtx_5080"])))
        self.assertFalse(silicon.fits(g2(), dict(G2, gpu_vendor="amd", gpu_models=["radeon_610m"])))

    def test_any_listed_model_fits(self):
        self.assertTrue(silicon.fits(g2(), dict(G2, cpu_models=["ryzen_9955hx", "ryzen_9955hx3d"],
                                                gpu_models=["rtx_5080", "rtx_5090"])))

    def test_a_hidden_discrete_gpu_isnt_checked(self):
        """The graphics mode can take the dGPU off PCI: only the iGPU is seen."""
        hidden = g2(gpus=(Gpu("amd", "Granite Ridge [Radeon 610M]"),))
        self.assertTrue(silicon.fits(hidden, dict(G2, gpu_models=["rtx_5080"])))

    def test_an_unnamed_gpu_is_checked_by_its_maker(self):
        unnamed = g2(gpus=(Gpu("nvidia"),))
        self.assertTrue(silicon.fits(unnamed, G2))
        self.assertFalse(silicon.fits(unnamed, dict(G2, gpu_vendor="amd")))

    def test_nothing_read_fits_anything(self):
        self.assertTrue(silicon.fits(Silicon(), dict(G2, cpu_vendor="intel")))


if __name__ == "__main__":
    unittest.main()
