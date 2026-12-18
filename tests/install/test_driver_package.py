# SPDX-License-Identifier: MIT
"""The DKMS package for the kernel driver (install/driver_package.py), its
PRE_BUILD (install/dkms_prepare.py), and the installer's choice between it
and the stock driver. Nothing here touches the system or the network."""

import dataclasses
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
import urllib.error
from unittest import mock

from install import dkms_prepare as prep
from install import driver_package as dp
from install import install
from install.platform import Abort
from tests import REPO_ROOT
from vendors import loader
from tests.machines.fake_machine import G1_KEY, G2_KEY

G2 = G2_KEY
G2_FILE = "hydroc-16-g2-amd-ryzen_9955hx3d-nvidia-rtx_5090.h"                # its machine file in patches/


def g2_package():
    config = loader.load()
    return dp.build(config.variants[G2], config.chassis["uniwill"], "uniwill",
                    config.patches_dir)


class Package(unittest.TestCase):

    def test_the_g2s(self):
        p = g2_package()
        self.assertEqual(p.module, "uniwill-laptop")
        self.assertEqual(p.machine, f"patches/brands/eluktronics/{G2_FILE}")
        self.assertEqual(sorted(p.files), [
            "dkms.conf", f"eluktronics-{G2_FILE}", "hook.patch", "machines.h",
            "machines.list.h", "prepare.py", "source.json"])
        self.assertIn(f'#include "eluktronics-{G2_FILE}"'.encode(),
                      p.files["machines.list.h"])
        source = json.loads(p.files["source.json"])
        self.assertEqual((source["module"], source["config"], source["ref"]),
                         ("uniwill-laptop", "CONFIG_UNIWILL_LAPTOP", "kernel"))

    def test_the_version_has_no_hyphen_and_follows_the_contents(self):
        """The pacman hook splits /usr/src/<name>-<version> at the last hyphen."""
        a, b = g2_package(), g2_package()
        self.assertRegex(a.version, r"^2\.[0-9a-f]{10}$")
        self.assertEqual(a.version, b.version)
        config = loader.load()
        v = config.variants[G2]
        with tempfile.TemporaryDirectory() as d:
            changed = os.path.join(d, G2_FILE)
            with open(v.driver_file) as fh, open(changed, "w") as out:
                out.write(fh.read() + "\n")
            moved = loader.Variant(v.key, v.path, v.brand, v.family, v.chassis, v.data,
                                   driver_file=changed, driver_flags=v.driver_flags)
            c = dp.build(moved, config.chassis["uniwill"], "uniwill", config.patches_dir)
        self.assertNotEqual(c.version, a.version)

    def test_dkms_conf(self):
        conf = g2_package().files["dkms.conf"].decode()
        self.assertIn('PRE_BUILD="prepare.py ${kernelver}"', conf)
        self.assertIn("CONFIG_UNIWILL_LAPTOP=m modules", conf)
        self.assertIn('AUTOINSTALL="yes"', conf)
        self.assertIn('BUILT_MODULE_NAME[0]="uniwill-laptop"', conf)

    def test_no_machine_file_no_package(self):
        config = loader.load()
        g1 = dataclasses.replace(config.variants[G1_KEY], driver_file=None)
        self.assertIsNone(dp.build(g1, config.chassis["uniwill"], "uniwill",
                                   config.patches_dir))

    def test_staged_with_prepare_executable_and_nothing_stale(self):
        p = g2_package()
        with tempfile.TemporaryDirectory() as root:
            stale = os.path.join(root, p.src.lstrip("/"), "uniwill-acpi.c")
            os.makedirs(os.path.dirname(stale))
            open(stale, "w").close()
            dst = dp.stage(p, root)
            self.assertEqual(sorted(os.listdir(dst)), sorted(p.files))
            self.assertTrue(os.access(os.path.join(dst, "prepare.py"), os.X_OK))
            self.assertFalse(os.access(os.path.join(dst, "dkms.conf"), os.X_OK))


class KernelTag(unittest.TestCase):

    def test_releases(self):
        for kver, tag in (("7.3.8-300.fc45.x86_64", "v7.3.8"),
                          ("7.3.0-1.fc45.x86_64", "v7.3"),
                          ("7.4.0-0.rc3.fc46.x86_64", "v7.4-rc3"),
                          ("6.12.4-arch1-1", "v6.12.4"),
                          ("6.19.0-rc1-1-default", "v6.19-rc1"),
                          ("7.3", "v7.3")):
            self.assertEqual(prep.kernel_tag(kver), tag, kver)

    def test_not_a_release(self):
        with self.assertRaises(prep.Failed):
            prep.kernel_tag("custom")


SOURCE = {"module": "uniwill-laptop", "config": "CONFIG_UNIWILL_LAPTOP",
          "git": "https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git",
          "path": "drivers/platform/x86/uniwill", "files": ["Makefile", "uniwill-acpi.c"],
          "ref": "kernel"}


class Fetch(unittest.TestCase):

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.build, self.cache = (os.path.join(self.dir, d) for d in ("build", "cache"))
        os.makedirs(self.build)

    def serve(self, files):
        seen = []

        def urlopen(req, timeout):
            seen.append(req)
            name = req.full_url.split("?")[0].rsplit("/", 1)[1]
            return io.BytesIO(files[name])
        return mock.patch.object(prep.urllib.request, "urlopen", side_effect=urlopen), seen

    def test_the_url_and_agent(self):
        self.assertEqual(prep.url(SOURCE, "v7.3.8", "Makefile"),
                         "https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git"
                         "/plain/drivers/platform/x86/uniwill/Makefile?h=v7.3.8")
        patch, seen = self.serve({"Makefile": b"obj", "uniwill-acpi.c": b"c"})
        with patch:
            prep.fetch(SOURCE, "v7.3.8", self.build, self.cache)
        self.assertEqual(seen[0].get_header("User-agent"), prep.USER_AGENT)

    def test_fetched_and_cached(self):
        patch, _ = self.serve({"Makefile": b"obj", "uniwill-acpi.c": b"c"})
        with patch:
            prep.fetch(SOURCE, "v7.3.8", self.build, self.cache)
        for d in (self.build, os.path.join(self.cache, "v7.3.8")):
            self.assertEqual(sorted(os.listdir(d)), ["Makefile", "uniwill-acpi.c"])

    def test_an_empty_answer_is_no_such_tag(self):
        patch, _ = self.serve({"Makefile": b"", "uniwill-acpi.c": b"c"})
        with patch, self.assertRaises(prep.Failed) as cm:
            prep.fetch(SOURCE, "v9.9.9", self.build, self.cache)
        self.assertIn("no v9.9.9 there", str(cm.exception))

    def test_offline_uses_the_cache(self):
        kept = os.path.join(self.cache, "v7.3.8")
        os.makedirs(kept)
        for n in SOURCE["files"]:
            with open(os.path.join(kept, n), "w") as fh:
                fh.write(n)
        with mock.patch.object(prep.urllib.request, "urlopen",
                               side_effect=urllib.error.URLError("offline")):
            where = prep.fetch(SOURCE, "v7.3.8", self.build, self.cache)
        self.assertIn("the cache", where)
        self.assertEqual(sorted(os.listdir(self.build)), ["Makefile", "uniwill-acpi.c"])

    def test_offline_without_a_cache_says_make_repair(self):
        with mock.patch.object(prep.urllib.request, "urlopen",
                               side_effect=urllib.error.URLError("offline")):
            with self.assertRaises(prep.Failed) as cm:
                prep.fetch(SOURCE, "v7.3.8", self.build, self.cache)
        self.assertIn("make repair", str(cm.exception))


@unittest.skipUnless(shutil.which("patch"), "needs patch(1)")
class Hook(unittest.TestCase):
    """The real hook.patch against the lines it anchors on."""

    TABLE = "static const struct dmi_system_id uniwill_dmi_table[] __initconst = {\n"

    def source(self, text):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        shutil.copy(os.path.join(REPO_ROOT, "patches", "chassis", "uniwill", "hook.patch"), d)
        with open(os.path.join(d, "uniwill-acpi.c"), "w") as fh:
            fh.write(text)
        return d

    def test_applies_where_the_table_opens(self):
        before = "x\n" * 2861 + "\n" + self.TABLE + "\t{\n\t\t.ident = \"X\",\n"
        d = self.source(before)
        prep.apply_hook(d)
        with open(os.path.join(d, "uniwill-acpi.c")) as fh:
            text = fh.read()
        self.assertEqual(text.count('#include "machines.h"'), 2)
        self.assertLess(text.index("UNIWILL_EXTRA_DESCRIPTORS"), text.index(self.TABLE))
        self.assertGreater(text.index("UNIWILL_EXTRA_DMI"), text.index(self.TABLE))

    def test_fails_loudly_when_upstream_moves_the_table(self):
        d = self.source("x\n" * 2861 + "\nstatic const struct dmi_system_id other[] = {\n\t{\n")
        with self.assertRaises(prep.Failed) as cm:
            prep.apply_hook(d)
        self.assertIn("doesn't apply", str(cm.exception))


class InstallChoice(unittest.TestCase):
    """install_module(): build the package, or rely on the kernel's own."""

    def go(self, pkg, stock):
        with mock.patch.object(install, "have", return_value=True), \
             mock.patch.object(install, "driver_package", return_value=pkg), \
             mock.patch.object(install, "remove_registrations") as removed, \
             mock.patch.object(install, "stock_binds", return_value=stock), \
             mock.patch.object(install, "install_package") as built, \
             mock.patch.object(install.kmod, "safe_to_reload", return_value=(True, "")), \
             mock.patch.object(install, "run",
                               return_value=subprocess.CompletedProcess([], 0, "", "")), \
             mock.patch.object(install, "MODULES_LOAD", tempfile.mkdtemp()), \
             mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            install.install_module()
        removed.assert_called_once()
        return built, out.getvalue()

    def test_the_g2_is_built(self):
        pkg = g2_package()
        built, _ = self.go(pkg, stock=False)
        built.assert_called_once_with(pkg)

    def test_nothing_built_once_upstream_has_it(self):
        built, out = self.go(g2_package(), stock=True)
        built.assert_not_called()
        self.assertIn(f"{G2_FILE} is upstream now", out)

    def test_no_machine_file_relies_on_the_stock_driver(self):
        built, out = self.go(None, stock=False)
        built.assert_not_called()
        self.assertIn("the kernel's own uniwill-laptop", out)

    def test_dkms_is_required(self):
        with mock.patch.object(install, "have", return_value=False), \
             mock.patch("sys.stdout"):
            with self.assertRaises(Abort):
                install.install_module()


class StockBinds(unittest.TestCase):

    def check(self, aliases):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        with open(os.path.join(d, "modalias"), "w") as fh:
            fh.write("dmi:bvnINSYDECorp.:bvrN.1.39ELU10:svnEluktronicsInc.:"
                     "pnHYDROC-16G2:pvrNotApplicable:\n")
        r = subprocess.CompletedProcess([], 0, "\n".join(aliases) + "\n", "")
        with mock.patch.object(install, "run", return_value=r):
            return install.stock_binds(dmi_dir=d)

    def test_an_alias_for_this_machine(self):
        self.assertTrue(self.check(["dmi*:svn*Eluktronics*:pn*HYDROC-16G2*:"]))

    def test_none(self):
        self.assertFalse(self.check(["dmi*:svn*TUXEDO*:pn*X6FR5*:", "wmi:ABBC0F6F"]))


if __name__ == "__main__":
    unittest.main()
