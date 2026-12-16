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
import subprocess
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


class UpToDateDriverTest(unittest.TestCase):
    """An unchanged driver package isn't rebuilt: its version is a hash of
    its contents, so the same version in DKMS for every kernel is the same
    build. Only kernels that lack it are built, and the module is reloaded
    only when what's loaded isn't DKMS's."""

    PKG = mock.Mock(module="uniwill-laptop", version="2.abc", machine="G2",
                    src="/usr/src/uniwill-laptop-2.abc")
    K = ["7.3.7", "7.3.8", "7.3.9"]

    def status(self, *kernels, extra=""):
        return "".join(f"uniwill-laptop/2.abc, {k}, x86_64: installed "
                       f"(Original modules exist)\n" for k in kernels) + \
            "nvidia/620.70.10, 7.3.8, x86_64: installed\n" + extra

    def drive(self, status, rebuild=False, loaded=True, running="7.3.8"):
        calls = []

        def fake_run(cmd, **kw):
            calls.append(cmd)
            out = status if cmd[:2] == ["dkms", "status"] else ""
            return subprocess.CompletedProcess(cmd, 0, out, "")
        uname = mock.Mock(release=running)
        with mock.patch.object(install, "have", return_value=True), \
             mock.patch.object(install, "driver_package", return_value=self.PKG), \
             mock.patch.object(install, "header_kernels", return_value=self.K), \
             mock.patch.object(install, "run", side_effect=fake_run), \
             mock.patch.object(install.os.path, "isdir", return_value=True), \
             mock.patch.object(install.os, "uname", return_value=uname), \
             mock.patch.object(install, "loaded_out_of_tree", return_value=loaded), \
             mock.patch.object(install, "stock_binds", return_value=False), \
             mock.patch.object(install, "purge_manual_installs"), \
             mock.patch.object(install, "remove_registrations") as removed, \
             mock.patch.object(install.kmod, "safe_to_reload", return_value=(True, "")), \
             mock.patch("install.driver_package.stage", return_value="/usr/src/x"), \
             mock.patch.object(install, "_load_at_boot"), \
             mock.patch("sys.stdout"):
            install.install_module(rebuild=rebuild)
        builds = [c[-1] for c in calls if c[:2] == ["dkms", "build"]]
        reloaded = ["modprobe", "-r", "uniwill-laptop"] in calls
        return builds, reloaded, removed.called

    def test_dkms_installed_parses_status(self):
        st = self.status("7.3.7", "7.3.9", extra="uniwill-laptop/2.abc, 7.3.8, x86_64: built\n")
        self.assertEqual(install.dkms_installed(st, "uniwill-laptop", "2.abc"),
                         {"7.3.7", "7.3.9"})
        self.assertEqual(install.dkms_installed(st, "uniwill-laptop", "2.other"), set())

    def test_unchanged_builds_nothing_and_doesnt_reload(self):
        self.assertEqual(self.drive(self.status(*self.K)), ([], False, False))

    def test_a_kernel_without_it_is_built_alone(self):
        builds, reloaded, removed = self.drive(self.status("7.3.7", "7.3.8"))
        self.assertEqual((builds, reloaded, removed), (["7.3.9"], False, False))

    def test_built_for_the_running_kernel_is_reloaded(self):
        builds, reloaded, _ = self.drive(self.status("7.3.7", "7.3.9"))
        self.assertEqual((builds, reloaded), (["7.3.8"], True))

    def test_the_stock_module_loaded_is_reloaded(self):
        self.assertEqual(self.drive(self.status(*self.K), loaded=False), ([], True, False))

    def test_a_changed_package_is_rebuilt_everywhere(self):
        old = "".join(f"uniwill-laptop/2.old, {k}, x86_64: installed\n" for k in self.K)
        self.assertEqual(self.drive(old), (self.K, True, True))

    def test_a_second_registration_means_a_full_rebuild(self):
        st = self.status(*self.K, extra="uniwill-laptop/2.old, 7.3.6, x86_64: installed\n")
        self.assertEqual(self.drive(st), (self.K, True, True))

    def test_rebuild_forces_it(self):
        self.assertEqual(self.drive(self.status(*self.K), rebuild=True), (self.K, True, True))

    def test_repair_always_rebuilds(self):
        with open(os.path.join(_ROOT, "install", "repair.py")) as fh:
            self.assertIn("install.install_module(rebuild=True)", fh.read())

    def test_make_passes_rebuild(self):
        with open(os.path.join(_ROOT, "Makefile")) as fh:
            self.assertIn("$(if $(REBUILD),--rebuild)", fh.read())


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
