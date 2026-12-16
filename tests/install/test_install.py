# SPDX-License-Identifier: MIT
"""The installer package (install/): which distribution, what it is told,
and the decisions it makes before changing anything.

Nothing here touches the system: every probe is patched or fed a fake.
"""

from tests import REPO_ROOT
import os
import re
import shutil
import tempfile
import unittest
from unittest import mock

from hydroc.cli import REPAIR_MODPROBE, REPAIR_MODULE, REPAIR_RELOAD
from install import install, repair
from install.arch import Arch
from install.fedora import Fedora
from install.opensuse import OpenSUSE
from install.platform import NEEDS, Abort, Platform, os_release

_ROOT = REPO_ROOT
K = "7.3.8-300.fc45.x86_64"


def osr(id_, like=""):
    return {"ID": id_, "ID_LIKE": like, "PRETTY_NAME": id_}


class DetectTest(unittest.TestCase):

    def test_by_id(self):
        self.assertIsInstance(install.detect(osr("fedora")), Fedora)
        self.assertIsInstance(install.detect(osr("arch")), Arch)
        self.assertIsInstance(install.detect(osr("opensuse-tumbleweed",
                                                 "opensuse suse")), OpenSUSE)

    def test_by_id_like(self):
        self.assertIsInstance(install.detect(osr("cachyos", "arch")), Arch)
        self.assertIsInstance(install.detect(osr("endeavouros", "arch")), Arch)
        self.assertIsInstance(install.detect(osr("nobara", "rhel centos fedora")),
                              Fedora)

    def test_an_exact_id_beats_a_family_match(self):
        # Arch by ID, Fedora only by ID_LIKE: the ID wins, whatever the order.
        for order in ([Fedora, Arch], [Arch, Fedora]):
            with mock.patch.object(install, "platforms", return_value=order):
                self.assertIsInstance(install.detect(osr("arch", "fedora")), Arch)

    def test_unknown_is_the_generic_platform(self):
        got = install.detect(osr("debian"))
        self.assertIs(type(got), Platform)
        self.assertIs(type(install.detect({})), Platform)

    def test_forced(self):
        self.assertIsInstance(install.detect(osr("debian"), force="arch"), Arch)
        self.assertIs(type(install.detect(osr("fedora"), force="generic")), Platform)
        with self.assertRaises(Abort):
            install.detect(osr("fedora"), force="gentoo")

    def test_os_release_is_unquoted(self):
        with tempfile.NamedTemporaryFile("w", delete=False) as fh:
            fh.write('# comment\nID=fedora\nID_LIKE="rhel centos"\n'
                     "PRETTY_NAME='Fedora Linux 45'\n\n")
        self.addCleanup(os.unlink, fh.name)
        r = os_release([fh.name])
        self.assertEqual(r["ID_LIKE"], "rhel centos")
        self.assertEqual(r["PRETTY_NAME"], "Fedora Linux 45")
        self.assertEqual(os_release(["/nonexistent"]), {})


class PlatformContractTest(unittest.TestCase):
    """Every platform module is one the installer can load and use."""

    def test_every_listed_module_has_a_platform(self):
        classes = install.platforms()
        self.assertEqual(len(classes), len(install.PLATFORMS))
        for cls in classes:
            self.assertTrue(issubclass(cls, Platform), cls)
            self.assertTrue(cls.ids, cls)

    def test_no_two_platforms_claim_the_same_id(self):
        seen = {}
        for cls in install.platforms():
            for i in cls.ids:
                self.assertNotIn(i, seen, f"{i}: {seen.get(i)} and {cls.key}")
                seen[i] = cls.key

    def test_every_platform_names_every_need(self):
        for cls in install.platforms() + [Platform]:
            p = cls({})
            with mock.patch("install.arch.subprocess.run", side_effect=OSError):
                for n in NEEDS:
                    self.assertTrue(p.package(n, K), (cls.key, n))

    def test_every_module_in_the_package_is_listed(self):
        """A platform file nobody added to PLATFORMS is never chosen."""
        here = os.path.join(_ROOT, "install")
        common = {"__init__", "__main__", "install", "repair", "platform",
                  "driver_package", "dkms_prepare", "models"}
        files = {f[:-3] for f in os.listdir(here) if f.endswith(".py")} - common
        self.assertEqual(files, set(install.PLATFORMS))

    def test_nothing_imports_the_stdlib_platform_by_accident(self):
        """Inside the package, `platform` means ours only when relative."""
        here = os.path.join(_ROOT, "install")
        for f in os.listdir(here):
            if f.endswith(".py"):
                with open(os.path.join(here, f)) as fh:
                    src = fh.read()
                self.assertIsNone(re.search(r"^\s*import platform\b", src, re.M), f)


class HintTest(unittest.TestCase):

    def test_fedora(self):
        p = Fedora(osr("fedora"))
        self.assertEqual(p.package("headers", K), f"kernel-devel-{K}")
        self.assertEqual(p.missing_hint(["headers", "webkit"], K),
                         [f"sudo dnf install kernel-devel-{K} webkitgtk6.0"])
        self.assertIn("git clone", p.acpi_call_hint())

    def test_arch_headers_follow_the_running_kernel(self):
        p = Arch(osr("cachyos", "arch"))
        done = mock.Mock(returncode=0, stdout="linux-cachyos\n")
        with mock.patch("install.arch.subprocess.run", return_value=done):
            self.assertEqual(p.package("headers", "6.18.1-2-cachyos"),
                             "linux-cachyos-headers")
        with mock.patch("install.arch.subprocess.run", side_effect=OSError):
            self.assertEqual(p.package("headers", "x"), "linux-headers")
        self.assertIn("acpi_call-dkms", p.acpi_call_hint())

    def test_arch_dedupes_base_devel(self):
        p = Arch(osr("arch"))
        self.assertEqual(p.missing_hint(["gcc", "make"], K), ["paru -S base-devel"])

    def test_opensuse_says_it_is_untested(self):
        p = OpenSUSE(osr("opensuse-tumbleweed"))
        self.assertEqual(p.package("headers", "6.12.3-1-default"),
                         "kernel-default-devel")
        lines = p.missing_hint(["gcc"], K)
        self.assertEqual(lines[0], "sudo zypper install gcc")
        self.assertIn("untested", lines[1])

    def test_generic_has_no_command_but_still_says_what(self):
        lines = Platform(osr("debian")).missing_hint(["gcc", "dkms"], K)
        self.assertEqual(lines[0], "install: gcc, dkms")

    def test_run_sh_refuses_a_missing_script(self):
        with self.assertRaises(FileNotFoundError):
            Platform().run_sh("no-such-script")


class SystemTest(unittest.TestCase):

    def test_an_image_based_system_is_refused(self):
        real = os.path.exists
        with mock.patch("install.install.os.path.exists",
                        side_effect=lambda p: p == "/run/ostree-booted" or real(p)):
            with self.assertRaises(Abort) as cm:
                install.check_system()
        self.assertIn("ostree", cm.exception.why)

    def test_no_systemd_is_refused(self):
        with mock.patch("install.install.os.path.exists", return_value=False), \
             mock.patch("install.install.os.path.isdir", return_value=False):
            with self.assertRaises(Abort) as cm:
                install.check_system()
        self.assertIn("systemd", cm.exception.why)


class DkmsTest(unittest.TestCase):

    def test_registrations_include_the_misnamed_one(self):
        status = ("uniwill-laptop/1.0.hydroc16, 7.3.8, x86_64: installed\n"
                  "uniwill-laptop/1.0.hydroc16, 7.3.7, x86_64: installed\n"
                  "uniwill-laptop-1.0/hydroc16, 7.3.6, x86_64: installed\n"
                  "nvidia/620.70.10, 7.3.8, x86_64: installed\n"
                  "acpi_call/1.2.2, 7.3.8, x86_64: installed\n")
        self.assertEqual(install.dkms_registrations(status),
                         [("uniwill-laptop", "1.0.hydroc16"),
                          ("uniwill-laptop-1.0", "hydroc16")])


class RepairPlanTest(unittest.TestCase):

    def c(self, ok, repair_kind=None):
        return {"ok": ok, "repair": repair_kind}

    def test_nothing_failed_nothing_to_do(self):
        self.assertEqual(repair.plan([self.c(True), self.c(True)]), [])

    def test_a_failed_check_without_a_repair_is_not_ours(self):
        self.assertEqual(repair.plan([self.c(False)]), [])

    def test_each_kind(self):
        for k in (REPAIR_MODULE, REPAIR_MODPROBE, REPAIR_RELOAD):
            self.assertEqual(repair.plan([self.c(False, k)]), [k])

    def test_a_rebuild_makes_a_reload_redundant(self):
        self.assertEqual(repair.plan([self.c(False, REPAIR_RELOAD),
                                      self.c(False, REPAIR_MODULE),
                                      self.c(False, REPAIR_MODPROBE)]),
                         [REPAIR_MODULE, REPAIR_MODPROBE])

    def test_bound_but_not_dkms_managed_is_rebuilt(self):
        """Passes, degraded: it will break on the next kernel update."""
        self.assertEqual(repair.plan([self.c(True, REPAIR_MODULE)]),
                         [REPAIR_MODULE])

    def test_a_healthy_system_is_left_alone_as_root_or_not(self):
        with mock.patch.object(repair, "diagnose", return_value=[self.c(True)]), \
             mock.patch.object(repair, "Hardware"), \
             mock.patch.object(install, "install_module") as im, \
             mock.patch("sys.stdout"):
            self.assertEqual(repair.main(Platform()), 0)
        im.assert_not_called()

    def test_repair_needs_root_before_it_touches_anything(self):
        with mock.patch.object(repair, "diagnose",
                               return_value=[self.c(False, REPAIR_MODULE)]), \
             mock.patch.object(repair, "Hardware"), \
             mock.patch.object(install.os, "geteuid", return_value=1000), \
             mock.patch.object(install, "install_module") as im, \
             mock.patch("sys.stdout"):
            with self.assertRaises(Abort):
                repair.main(Platform())
        im.assert_not_called()

    def test_a_reload_is_refused_without_a_module_to_load_back(self):
        with mock.patch.object(install.kmod, "safe_to_reload",
                               return_value=(False, "no module tree")), \
             mock.patch.object(install, "run") as run:
            with self.assertRaises(Abort) as cm:
                repair.reload_driver()
        run.assert_not_called()
        self.assertIn("no module tree", cm.exception.why)


class MakefileTest(unittest.TestCase):
    """The Makefile only hands off -- to the package, as a module."""

    def setUp(self):
        with open(os.path.join(_ROOT, "Makefile")) as fh:
            self.src = fh.read()

    def test_targets(self):
        for t in ("install", "check", "repair"):
            self.assertRegex(self.src, rf"(?m)^{t}:")
        self.assertRegex(self.src, r"(?m)^\.PHONY:.*\binstall\b.*\bcheck\b.*\brepair\b")

    def test_root_ignores_the_environment_and_user_site(self):
        self.assertIn("-E -s -m install", self.src)

    def test_never_run_as_a_file(self):
        """python3 install/install.py would put install/ first on sys.path,
        and platform.py would shadow the standard library's."""
        self.assertNotRegex(self.src, r"install/\w+\.py")


class ShellPluginsTest(unittest.TestCase):
    """The DMS plugin and the matugen palette land in the invoking user's
    config, only when their shell is there, and survive a moved checkout."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = self.tmp.name
        self.config = os.path.join(self.home, ".config")
        self.ids = (os.getuid(), os.getgid())
        self.no_matugen = mock.patch.object(install, "have", return_value=False)
        self.no_matugen.start()
        self.addCleanup(self.no_matugen.stop)

    def dms(self):
        os.makedirs(os.path.join(self.config, "DankMaterialShell"))

    def link(self):
        return os.path.join(self.config, "DankMaterialShell", "plugins",
                            install.DMS_PLUGIN_ID)

    def matugen(self):
        return os.path.join(self.config, "matugen", "config.toml")

    def test_nothing_is_added_without_the_shell(self):
        self.assertEqual(install.link_dms_plugin(self.config, *self.ids), "absent")
        self.assertEqual(install.register_matugen_template(self.home, *self.ids),
                         "absent")
        self.assertFalse(os.path.exists(self.config))

    def test_the_plugin_is_linked_to_this_checkout(self):
        self.dms()
        self.assertEqual(install.link_dms_plugin(self.config, *self.ids), "linked")
        self.assertEqual(os.path.realpath(self.link()),
                         os.path.realpath(os.path.join(install.PLUGINS, "dms")))
        self.assertTrue(os.path.isfile(os.path.join(self.link(), "plugin.json")))
        self.assertEqual(install.link_dms_plugin(self.config, *self.ids), "present")

    def test_the_id_is_the_plugins_own(self):
        import json
        with open(os.path.join(install.PLUGINS, "dms", "plugin.json")) as fh:
            self.assertEqual(json.load(fh)["id"], install.DMS_PLUGIN_ID)

    def test_an_older_checkouts_link_is_replaced(self):
        self.dms()
        os.makedirs(os.path.dirname(self.link()))
        os.symlink("/old/checkout/dms-plugin/hydrocontrol", self.link())
        self.assertEqual(install.link_dms_plugin(self.config, *self.ids), "linked")
        self.assertEqual(os.path.realpath(self.link()),
                         os.path.realpath(os.path.join(install.PLUGINS, "dms")))

    def test_a_copy_of_the_users_own_is_left_alone(self):
        self.dms()
        os.makedirs(self.link())
        self.assertEqual(install.link_dms_plugin(self.config, *self.ids), "occupied")
        self.assertFalse(os.path.islink(self.link()))

    def test_the_template_is_appended_once(self):
        os.makedirs(os.path.dirname(self.matugen()))
        with open(self.matugen(), "w") as fh:
            fh.write("[config]\n\n[templates.other]\ninput_path = '/x'\n")
        self.assertEqual(install.register_matugen_template(self.home, *self.ids),
                         "registered")
        self.assertEqual(install.register_matugen_template(self.home, *self.ids),
                         "present")
        with open(self.matugen()) as fh:
            text = fh.read()
        self.assertEqual(text.count("[templates.hydrocontrol]"), 1)
        self.assertIn("[templates.other]\ninput_path = '/x'\n", text)
        self.assertIn(f"input_path = '{install.PLUGINS}/matugen/hydrocontrol.css'", text)
        # where the desktop app reads it; matugen wants absolute paths
        self.assertIn(f"output_path = '{self.config}/hydroc/palette.css'", text)

    def test_a_moved_checkout_updates_only_its_own_table(self):
        os.makedirs(os.path.dirname(self.matugen()))
        with open(self.matugen(), "w") as fh:
            fh.write("[templates.hydrocontrol]\ninput_path = '/old/matugen/hydrocontrol.css'\n"
                     "output_path = '/keep'\n\n[templates.other]\ninput_path = '/x'\n")
        self.assertEqual(install.register_matugen_template(self.home, *self.ids),
                         "updated")
        with open(self.matugen()) as fh:
            text = fh.read()
        self.assertNotIn("/old/", text)
        self.assertIn("output_path = '/keep'", text)
        self.assertIn("[templates.other]\ninput_path = '/x'\n", text)

    def test_dms_without_a_matugen_config_gets_one(self):
        self.dms()
        self.assertEqual(install.register_matugen_template(self.home, *self.ids),
                         "registered")
        with open(self.matugen()) as fh:
            self.assertTrue(fh.read().startswith("[config]\n"))

    def test_only_a_sudo_user_is_served(self):
        with mock.patch.dict(os.environ, {"SUDO_USER": "root"}):
            self.assertIsNone(install.invoking_user())
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(install.invoking_user())


if __name__ == "__main__":
    unittest.main()


class RunningDaemonTest(unittest.TestCase):
    """A reinstall must reach a daemon that is already running.

    hydroc-server runs from the checkout and loads its code once. The
    installer rewrote its unit and reloaded systemd, but left a running
    daemon alone -- so after an update the UI kept talking to the old code
    until a reboot. Seen on a G2: modes unlocked in the code, the daemon
    started that morning still reporting the EC read-only, and the mode
    buttons doing nothing.
    """

    def calls(self, bleak, dock=False):
        with tempfile.TemporaryDirectory() as d, \
             mock.patch.object(install, "SYSTEMD", d), \
             mock.patch.object(install, "run") as run, \
             mock.patch("builtins.print"):
            install.install_units(bleak, dock)
        return [c.args[0] for c in run.call_args_list]

    def test_a_running_daemon_is_restarted_after_the_reload(self):
        calls = self.calls(bleak=False)
        restart = ["systemctl", "try-restart", "hydroc-server.service"]
        self.assertIn(restart, calls)
        self.assertGreater(calls.index(restart),
                           calls.index(["systemctl", "daemon-reload"]))

    def test_it_is_not_started_when_it_was_not_running(self):
        """try-restart, not restart: the desktop app starts it on demand."""
        for c in self.calls(bleak=True):
            self.assertNotIn(c[:2], (["systemctl", "restart"],
                                     ["systemctl", "start"]))

    def test_lpp_is_reached_too_where_it_is_installed(self):
        self.assertIn(["systemctl", "try-restart", "hydroc-lpp.service"],
                      self.calls(bleak=True))
        self.assertNotIn(["systemctl", "try-restart", "hydroc-lpp.service"],
                         self.calls(bleak=False))

    def test_the_dock_sidecar_runs_where_config_has_a_dock(self):
        """It was installed but left disabled everywhere, so an owner who
        missed one warning never saw the dock in the app."""
        calls = self.calls(bleak=True, dock=True)
        enable = ["systemctl", "enable", "hydroc-lpp.service"]
        start = ["systemctl", "start", "hydroc-lpp.service"]
        self.assertIn(enable, calls)
        self.assertIn(start, calls)
        # After the try-restart, so a running one isn't started twice.
        self.assertGreater(calls.index(start),
                           calls.index(["systemctl", "try-restart", "hydroc-lpp.service"]))

    def test_nor_without_a_dock_or_without_bleak(self):
        for bleak, dock in ((True, False), (False, True), (False, False)):
            for c in self.calls(bleak, dock):
                self.assertFalse(c[:2] in (["systemctl", "enable"], ["systemctl", "start"])
                                 and c[2] == "hydroc-lpp.service", (bleak, dock))

    def test_has_dock_reads_the_family(self):
        from vendors import loader
        variants = loader.load().variants
        self.assertTrue(install.has_dock(variants["eluktronics/hydroc-16/g2"]))
        self.assertFalse(install.has_dock(None))

    def test_the_oneshot_units_are_not_rerun(self):
        """hydroc-apply would write the saved profile again mid-install."""
        for c in self.calls(bleak=True):
            if c[:2] == ["systemctl", "try-restart"]:
                self.assertNotIn(c[2], ("hydroc-apply.service",
                                        "hydroc-resume.service"))
