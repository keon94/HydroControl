# SPDX-License-Identifier: MIT
"""Root runs only code root alone can change.

Two ways this failed. kbctrl.hardware (now engine.lighting.keyboard) put every home's ~/.local site-packages
and pipx venv at the front of sys.path, inside a daemon running as root, so a
file any account dropped there ran as root. And the desktop window handed
pkexec the checkout's own install.sh and package, so whatever could edit the
checkout chose what the user then approved in a password dialog.

The temporary trees here are owned by the user running the tests, which is
exactly the untrusted case: nothing below may treat them as safe for root.
"""

from tests import REPO_ROOT
import os
import sys
import tempfile
import unittest
from unittest import mock

from engine.lighting import keyboard as kb
from engine.security import trust

try:
    from desktop.window import privilege as desktop
    HAVE_GTK = True
except Exception:  # noqa: BLE001 -- GTK4/WebKit absent
    HAVE_GTK = False


def _venv(base):
    site = os.path.join(base, "venvs", "ite8291r3-ctl", "lib", "python3.14",
                        "site-packages")
    os.makedirs(os.path.join(site, "ite8291r3_ctl"))
    return site


class TrustTest(unittest.TestCase):

    def test_a_tree_you_own_is_not_roots(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(trust.root_only(d))
            self.assertFalse(trust.tree_root_only(d))

    def test_root_owned_system_directory_is(self):
        self.assertTrue(trust.root_only("/usr/bin"))

    def test_missing_path_is_not_trusted(self):
        self.assertFalse(trust.root_only("/nonexistent/openchassis"))

    @unittest.skipIf(os.geteuid() == 0, "a root test run owns its temp files")
    def test_a_root_owned_path_inside_a_user_home_is_not(self):
        # The chain matters, not only the leaf: a root-owned file under a
        # directory you own can be renamed away and replaced.
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(trust.root_only(os.path.join(d, "x")))


class RootSearchPathTest(unittest.TestCase):

    def test_root_never_searches_a_home(self):
        with tempfile.TemporaryDirectory() as home:
            _venv(os.path.join(home, ".local", "share", "pipx"))
            os.makedirs(os.path.join(home, ".local", "lib", "python3.14",
                                     "site-packages"))
            with mock.patch.dict(os.environ, {"HOME": home,
                                              "SUDO_USER": "nobody"}):
                paths = kb._ite_search_paths(euid=0)
        self.assertFalse([p for p in paths if p.startswith(home)], paths)
        self.assertFalse([p for p in paths if p.startswith("/home/")], paths)

    def test_root_rejects_a_global_pipx_it_does_not_own(self):
        with tempfile.TemporaryDirectory() as base:
            _venv(base)
            with mock.patch.dict(os.environ, {"PIPX_GLOBAL_HOME": base}):
                self.assertEqual(kb._ite_search_paths(euid=0), [])

    def test_a_user_keeps_their_own_pipx_venv(self):
        with tempfile.TemporaryDirectory() as home:
            site = _venv(os.path.join(home, ".local", "share", "pipx"))
            with mock.patch.dict(os.environ, {"HOME": home}):
                self.assertIn(site, kb._ite_search_paths(euid=1000))

    def test_paths_are_appended_not_put_first(self):
        with open(kb.__file__) as fh:
            src = fh.read()
        self.assertNotIn("sys.path.insert(0", src)
        self.assertNotIn('glob("/home/*")', src)


@unittest.skipUnless(HAVE_GTK, "GTK4/WebKit not available")
class PrivilegedRootTest(unittest.TestCase):

    def _tree(self, d):
        open(os.path.join(d, "Makefile"), "w").close()
        for sub in ("engine", "install", "vendors", "config", "patches", "api", "desktop", "web"):
            os.makedirs(os.path.join(d, sub))

    def test_a_checkout_you_can_edit_is_never_offered(self):
        with tempfile.TemporaryDirectory() as d:
            self._tree(d)
            with mock.patch.object(desktop, "INSTALL_ROOT", d):
                root, why = desktop.privileged_root(here=d)
        self.assertIsNone(root)
        self.assertIn("Refusing", why)

    def test_repair_does_not_reach_pkexec_without_a_root_copy(self):
        with tempfile.TemporaryDirectory() as d:
            self._tree(d)
            with mock.patch.object(desktop, "INSTALL_ROOT", d), \
                 mock.patch.object(desktop, "privileged_root",
                                   return_value=(None, "Refusing: test")), \
                 mock.patch.object(desktop, "system_tool", return_value="/usr/bin/pkexec"):
                command = desktop.repair_command()
        self.assertEqual(command.argv, ())
        self.assertIn("Refusing", command.refused)

    def test_the_deployed_copy_is_offered_when_it_is_roots(self):
        with mock.patch.object(desktop.trust, "root_only", return_value=True), \
             mock.patch.object(desktop.trust, "tree_root_only", return_value=True):
            root, _ = desktop.privileged_root(here="/opt/openchassis")
        self.assertEqual(root, "/opt/openchassis")

    def test_the_installer_package_must_be_roots_too(self):
        """make repair runs install/ as root; a user-writable install/ in an
        otherwise root-owned tree would choose what that is."""
        def tree(path):
            return not path.endswith("/install")
        with mock.patch.object(desktop.trust, "root_only", return_value=True), \
             mock.patch.object(desktop.trust, "tree_root_only", side_effect=tree), \
             mock.patch.object(desktop, "INSTALL_ROOT", "/opt/openchassis"):
            root, _ = desktop.privileged_root(here="/opt/openchassis")
        self.assertIsNone(root)

    def test_repair_is_make_repair_in_the_trusted_tree(self):
        with mock.patch.object(desktop, "privileged_root",
                               return_value=("/opt/openchassis", "")), \
             mock.patch.object(desktop, "system_tool", side_effect=lambda c: f"/usr/bin/{c}"):
            command = desktop.repair_command()
        self.assertEqual(command.argv,
                         ("/usr/bin/pkexec", "/usr/bin/make", "-C", "/opt/openchassis", "repair"))

    def test_a_refused_command_never_runs(self):
        told = []
        with mock.patch.object(desktop.Gio.Subprocess, "new") as new:
            desktop.run(desktop.Command(refused="Refusing: test"), told.append)
        new.assert_not_called()
        self.assertEqual(told, [desktop.Outcome(ok=False, error="Refusing: test")])

    def test_the_daemon_starts_through_systemd_when_its_unit_is_there(self):
        with mock.patch.object(desktop, "system_tool", side_effect=lambda c: f"/usr/bin/{c}"), \
             mock.patch.object(desktop, "privileged_root") as root:
            command = desktop.start_command(installed=True)
        self.assertEqual(command.argv,
                         ("/usr/bin/pkexec", "/usr/bin/systemctl", "start", "openchassis-server.service"))
        root.assert_not_called()

    def test_without_a_unit_only_the_trusted_tree_is_started(self):
        with mock.patch.object(desktop, "system_tool", return_value="/usr/bin/pkexec"), \
             mock.patch.object(desktop, "privileged_root", return_value=(None, "Refusing: test")):
            command = desktop.start_command(installed=False)
        self.assertEqual(command.refused, "Refusing: test")

    def test_without_a_unit_the_system_python_runs_isolated_from_the_cwd(self):
        """Not the window's own interpreter, which may be a virtualenv the
        user can edit, and -P so the working directory isn't imported from."""
        with mock.patch.object(desktop, "system_tool", side_effect=lambda c: f"/usr/bin/{c}"), \
             mock.patch.object(desktop, "privileged_root", return_value=("/opt/openchassis", "")):
            command = desktop.start_command(installed=False)
        self.assertEqual(command.argv, ("/usr/bin/pkexec", "/usr/bin/env", "PYTHONPATH=/opt/openchassis",
                                        "/usr/bin/python3", "-P", "-m", "engine.server"))

    def test_tools_are_looked_up_in_the_system_dirs_only(self):
        with mock.patch.object(desktop.shutil, "which", return_value="/usr/bin/make") as which, \
             mock.patch.object(desktop.trust, "root_only", return_value=True):
            self.assertEqual(desktop.system_tool("make"), "/usr/bin/make")
        which.assert_called_once_with("make", path=desktop.SYSTEM_PATH)
        self.assertNotIn(os.path.expanduser("~"), desktop.SYSTEM_PATH)

    def test_a_tool_someone_else_can_change_is_refused(self):
        with mock.patch.object(desktop.shutil, "which", return_value="/usr/bin/make"), \
             mock.patch.object(desktop.trust, "root_only", return_value=False):
            self.assertIsNone(desktop.system_tool("make"))
        with mock.patch.object(desktop, "system_tool", side_effect=lambda c: None if c == "make" else f"/usr/bin/{c}"):
            self.assertIn("make is not installed", desktop.repair_command().refused)


if __name__ == "__main__":
    unittest.main()
