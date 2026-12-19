# SPDX-License-Identifier: MIT
"""The installer deploys a root-owned copy, and root runs only that.

Finding #4 of the 2026-11-18 review: the installer wrote units whose
WorkingDirectory and PYTHONPATH were the checkout, so anything that could
write to the checkout chose what root ran at the next restart. install.deploy
now copies the tree to /opt/openchassis and the installer points every unit
there (tests/install/test_install.py holds the installer to it).

Everything here runs as the ordinary user with root=False: ownership is the
one thing that needs root, and trust.py's tests cover how it is judged. What
is checked is what gets copied, what never does, the modes, and that the
installer and the window agree on where the copy lives.
"""

import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from unittest import mock

from install import deploy
from install.models import Skipped
from tests import REPO_ROOT as _ROOT

HAVE_GIT = shutil.which("git") is not None


def _read(name):
    with open(os.path.join(_ROOT, name), encoding="utf-8") as fh:
        return fh.read()


def _write(path, text="x", mode=0o644):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.chmod(path, mode)


def _git(cwd, *args):
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": cwd,
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
           "GIT_CONFIG_NOSYSTEM": "1"}
    subprocess.run(("git", *args), cwd=cwd, env=env, check=True,
                   capture_output=True)


class _Tmp(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.src = os.path.join(self.tmp, "checkout")
        self.dest = os.path.join(self.tmp, "opt", "openchassis")
        os.makedirs(os.path.dirname(self.dest))
        # Where other people's secrets live, for links to point at.
        self.secret = os.path.join(self.tmp, "home-secret")
        _write(self.secret, "secret")

    def tree(self):
        _write(os.path.join(self.src, "Makefile"), "install:\n")
        _write(os.path.join(self.src, "install", "install.py"), "# installer\n")
        _write(os.path.join(self.src, "tools", "probe.py"), "#!/usr/bin/env python3\n", 0o775)
        _write(os.path.join(self.src, "engine", "__init__.py"), "", 0o664)
        _write(os.path.join(self.src, "engine", "server", "main.py"), "# server\n")
        _write(os.path.join(self.src, "engine", "extra.py"), "# extra\n")
        _write(os.path.join(self.src, "patches", "chassis", "x", "hook.patch"))

    def deploy(self):
        return deploy.deploy(self.src, self.dest, root=False)


@unittest.skipUnless(HAVE_GIT, "git not installed")
class FromACheckoutTest(_Tmp):

    def setUp(self):
        super().setUp()
        self.tree()
        _git(self.src, "init", "-q")
        _git(self.src, "add", "-A")
        _git(self.src, "commit", "-qm", "init")
        # After the commit: none of these is tracked.
        _write(os.path.join(self.src, "tmp", "probe-dump.json"), "{}")
        _write(os.path.join(self.src, "engine", "__pycache__", "server.pyc"))
        os.makedirs(os.path.join(self.src, "vendor-files"))
        os.symlink(self.secret, os.path.join(self.src, "vendor-files", "117.ELUK"))

    def test_only_tracked_files_are_deployed(self):
        r = self.deploy()
        got = sorted(os.path.relpath(os.path.join(d, f), self.dest)
                     for d, _, fs in os.walk(self.dest) for f in fs)
        self.assertEqual(got, ["Makefile", "build.json", "engine/__init__.py",
                               "engine/extra.py", "engine/server/main.py",
                               "install/install.py", "patches/chassis/x/hook.patch",
                               "tools/probe.py"])
        self.assertEqual(r.copied, 7)

    def test_nothing_is_writable_by_group_or_others(self):
        self.deploy()
        for d, dirs, files in os.walk(self.dest):
            for n in dirs + files:
                st = os.lstat(os.path.join(d, n))
                self.assertFalse(stat.S_ISLNK(st.st_mode), n)
                self.assertEqual(st.st_mode & 0o022, 0, n)
        self.assertEqual(os.stat(self.dest).st_mode & 0o777, 0o755)

    def test_the_execute_bit_is_kept_and_nothing_else(self):
        self.deploy()
        mode = lambda p: os.stat(os.path.join(self.dest, p)).st_mode & 0o777
        self.assertEqual(mode("tools/probe.py"), 0o755)
        self.assertEqual(mode("engine/__init__.py"), 0o644)
        self.assertEqual(mode("engine"), 0o755)

    def test_the_build_is_stamped_since_there_is_no_git_in_opt(self):
        r = self.deploy()
        with open(os.path.join(self.dest, "build.json"), encoding="utf-8") as fh:
            stamp = json.load(fh)
        self.assertEqual(stamp, r.stamp)
        self.assertRegex(stamp["commit"], r"^[0-9a-f]{12}$")
        self.assertFalse(stamp["dirty"])
        self.assertEqual(stamp["source"], "deployed")

    def test_a_modified_tracked_file_marks_the_stamp_dirty(self):
        _write(os.path.join(self.src, "engine", "server", "main.py"), "# changed\n")
        r = self.deploy()
        self.assertTrue(r.stamp["dirty"])
        with open(os.path.join(self.dest, "engine", "server", "main.py")) as fh:
            self.assertEqual(fh.read(), "# changed\n")

    def test_a_tracked_symlink_is_skipped_and_reported(self):
        os.symlink(self.secret, os.path.join(self.src, "engine", "link.py"))
        _git(self.src, "add", "engine/link.py")
        r = self.deploy()
        self.assertIn(Skipped("engine/link.py", "symlink"), r.skipped)
        self.assertFalse(os.path.lexists(
            os.path.join(self.dest, "engine", "link.py")))

    def test_a_tracked_file_swapped_for_a_symlink_is_not_followed(self):
        """The race: listed as a file, a symlink by the time it is read."""
        p = os.path.join(self.src, "engine", "extra.py")
        os.remove(p)
        os.symlink(self.secret, p)
        r = self.deploy()
        self.assertIn(Skipped("engine/extra.py", "symlink"), r.skipped)
        self.assertFalse(os.path.lexists(
            os.path.join(self.dest, "engine", "extra.py")))

    def test_a_directory_swapped_for_a_symlink_stops_the_deploy(self):
        shutil.rmtree(os.path.join(self.src, "engine"))
        elsewhere = os.path.join(self.tmp, "elsewhere")
        _write(os.path.join(elsewhere, "server.py"), "not ours")
        _write(os.path.join(elsewhere, "__init__.py"), "not ours")
        os.symlink(elsewhere, os.path.join(self.src, "engine"))
        with self.assertRaises(deploy.DeployError):
            self.deploy()
        self.assertFalse(os.path.exists(self.dest))

    def test_a_redeploy_replaces_the_old_copy_entirely(self):
        self.deploy()
        _git(self.src, "rm", "-q", "engine/extra.py")
        _git(self.src, "commit", "-qm", "drop")
        self.deploy()
        self.assertFalse(os.path.exists(
            os.path.join(self.dest, "engine", "extra.py")))
        self.assertTrue(os.path.isfile(os.path.join(self.dest, "Makefile")))
        # No stage or backup trees left beside it.
        self.assertEqual(os.listdir(os.path.dirname(self.dest)),
                         ["openchassis"])

    def test_a_failed_deploy_leaves_the_previous_copy_alone(self):
        self.deploy()
        before = sorted(os.listdir(os.path.join(self.dest, "engine")))
        with mock.patch.object(deploy, "_copy_one",
                               side_effect=deploy.DeployError("boom")):
            with self.assertRaises(deploy.DeployError):
                self.deploy()
        self.assertEqual(sorted(os.listdir(os.path.join(self.dest, "engine"))),
                         before)
        self.assertEqual(os.listdir(os.path.dirname(self.dest)),
                         ["openchassis"])

    def test_a_checkout_swapped_for_a_symlink_mid_deploy_changes_nothing(self):
        """The race: once opened, the checkout is renamed away and a symlink
        to somewhere else -- /etc, say -- put in its place. What is listed,
        read and stamped is still the tree opened."""
        elsewhere = os.path.join(self.tmp, "elsewhere")
        shutil.copytree(self.src, elsewhere, symlinks=True)
        _write(os.path.join(elsewhere, "openchassis", "server", "main.py"), "# someone else's\n")
        real = deploy.manifest

        def swap_then_list(fd, owner):
            os.rename(self.src, self.src + ".away")
            os.symlink(elsewhere, self.src)
            return real(fd, owner)
        with mock.patch.object(deploy, "manifest", side_effect=swap_then_list):
            r = self.deploy()
        with open(os.path.join(self.dest, "engine", "server", "main.py")) as fh:
            self.assertEqual(fh.read(), "# server\n")
        self.assertFalse(r.stamp["dirty"])

    def test_a_checkout_git_cannot_read_is_refused_not_copied_whole(self):
        with mock.patch.object(deploy, "_git",
                               side_effect=deploy.DeployError("no git")):
            with self.assertRaises(deploy.DeployError):
                self.deploy()
        self.assertFalse(os.path.exists(self.dest))


class FromAnArchiveTest(_Tmp):
    """An unpacked archive (a downloaded ZIP): no git, so every regular file."""

    def setUp(self):
        super().setUp()
        self.tree()
        _write(os.path.join(self.src, "build.json"),
               json.dumps({"commit": "abc", "source": "deployed"}))
        _write(os.path.join(self.src, "engine", "__pycache__", "server.cpython.pyc"))
        os.symlink(self.secret, os.path.join(self.src, "engine", "link.py"))

    def test_regular_files_are_copied_and_its_stamp_kept(self):
        r = self.deploy()
        self.assertIsNone(r.stamp)
        with open(os.path.join(self.dest, "build.json")) as fh:
            self.assertEqual(json.load(fh)["commit"], "abc")
        self.assertTrue(os.path.isfile(os.path.join(self.dest, "engine", "server", "main.py")))
        self.assertFalse(os.path.exists(os.path.join(self.dest, "engine", "__pycache__")))
        self.assertFalse(os.path.lexists(os.path.join(self.dest, "engine", "link.py")))
        self.assertIn(Skipped("engine/link.py", "symlink"), r.skipped)


class RefusalsTest(_Tmp):

    def setUp(self):
        super().setUp()
        self.tree()

    def test_a_symlink_at_the_destination_is_not_replaced(self):
        os.symlink(self.src, self.dest)
        with self.assertRaises(deploy.DeployError):
            self.deploy()
        self.assertTrue(os.path.islink(self.dest))

    def test_deploying_the_deployed_copy_onto_itself_is_refused(self):
        with self.assertRaises(deploy.DeployError):
            deploy.deploy(self.src, self.src, root=False)

    def test_something_that_is_not_openchassis_is_refused(self):
        for mark in ("Makefile", "install/install.py", "engine/server/main.py"):
            with self.subTest(mark):
                os.rename(os.path.join(self.src, mark), os.path.join(self.tmp, "aside"))
                try:
                    with self.assertRaises(deploy.DeployError):
                        self.deploy()
                finally:
                    os.rename(os.path.join(self.tmp, "aside"), os.path.join(self.src, mark))
        self.assertFalse(os.path.exists(self.dest))

    def test_as_root_a_parent_others_can_write_is_refused(self):
        with mock.patch.object(deploy.trust, "root_only", return_value=False), \
             mock.patch.object(deploy, "manifest") as listing:
            with self.assertRaises(deploy.DeployError):
                deploy.deploy(self.src, self.dest, root=True)
        listing.assert_not_called()

    def test_paths_that_climb_out_are_refused(self):
        fd = os.open(self.src, os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, fd)
        for bad in ("../x", "a/../../x", "/etc/passwd", "a//b"):
            with self.assertRaises(deploy.DeployError, msg=bad):
                deploy.open_beneath(fd, bad)

    def test_git_runs_as_the_checkouts_owner_when_we_are_root(self):
        with mock.patch.object(deploy.os, "geteuid", return_value=0):
            kw = deploy._as_owner(4242)
        self.assertEqual(kw["user"], 4242)
        self.assertEqual(kw["extra_groups"], [])

    def test_the_owner_git_runs_as_is_read_from_the_handle(self):
        """Not from the path: that could be pointed at a root-owned tree for
        the one stat, so git ran as root in a repository someone else's
        config names commands for."""
        import inspect
        src = inspect.getsource(deploy)
        self.assertNotIn("os.stat(src)", src)
        self.assertNotIn("os.stat(path)", src)
        self.assertIn("os.fstat(src_fd).st_uid", src)

    def test_a_file_not_the_checkouts_owners_is_refused(self):
        """Root's, hard-linked into the checkout: root would read it into
        /opt for anyone to see."""
        fd = deploy.open_tree(os.path.realpath(self.src))
        self.addCleanup(os.close, fd)
        stage = os.path.join(self.tmp, "stage")
        os.mkdir(stage)
        with self.assertRaises(deploy.DeployError):
            deploy._copy_one(fd, "engine/server/main.py", stage, os.getuid() + 1, False, set())
        self.assertFalse(os.path.exists(os.path.join(stage, "openchassis", "server", "main.py")))

    def test_a_symlink_on_the_way_to_the_checkout_is_refused(self):
        link = os.path.join(self.tmp, "via-link")
        os.symlink(self.src, link)
        with self.assertRaises(deploy.DeployError):
            deploy.open_tree(link)          # unresolved: a symlink on the way


@unittest.skipUnless(HAVE_GIT and os.path.exists(os.path.join(_ROOT, ".git")),
                     "needs this checkout and git")
class ThisCheckoutTest(unittest.TestCase):
    """Deploying the real tree gives what the window's privileged_root()
    checks and what root runs."""

    def listing(self):
        fd = deploy.open_tree(os.path.realpath(_ROOT))
        try:
            return deploy.manifest(fd, os.fstat(fd).st_uid)
        finally:
            os.close(fd)

    def test_the_deployed_tree_has_what_root_runs(self):
        names = set(self.listing())
        for need in ("Makefile", "install/install.py", "install/deploy.py",
                     "install/systemd/openchassis-server.service",
                     "engine/server/main.py", "engine/security/trust.py",
                     "vendors/loader.py", "web/dist/index.html",
                     "desktop/window/privilege.py",
                     "desktop/openchassis.desktop"):
            self.assertIn(need, names)
        for top in ("engine", "install", "vendors", "config", "patches", "api", "desktop", "web"):
            self.assertTrue(any(n.startswith(top + "/") for n in names), top)

    def test_nothing_untracked_goes(self):
        names = self.listing()
        self.assertFalse([n for n in names if n.startswith("tmp/")])
        self.assertFalse([n for n in names if "__pycache__" in n])


if __name__ == "__main__":
    unittest.main()
