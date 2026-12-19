# SPDX-License-Identifier: MIT
"""Desktop notifications: sent as the user at the keyboard, to their own
session bus, each replacing the last; nothing without a session."""

import os
import tempfile
import unittest
from unittest import mock

from engine.support import notify


class CommandTest(unittest.TestCase):

    def setUp(self):
        self.run = tempfile.TemporaryDirectory()
        self.addCleanup(self.run.cleanup)
        open(os.path.join(self.run.name, "bus"), "w").close()
        real = os.path.join

        def join(a, *rest):
            if a == "/run/user/1000":
                a = self.run.name
            return real(a, *rest)
        for target, kw in ((notify.os.path, {"join": join}),
                           (notify.shutil, {"which": lambda _: "/usr/bin/notify-send"})):
            for name, fn in kw.items():
                p = mock.patch.object(target, name, side_effect=fn)
                p.start()
                self.addCleanup(p.stop)

    def test_as_root_it_runs_as_the_user_on_their_bus(self):
        argv, env = notify.command("Preset Beast applied", "", 1000, None, as_root=True)
        self.assertEqual(argv[0], "setpriv")
        self.assertIn("--reuid=1000", argv)
        self.assertEqual(argv[-2:], ["--", "Preset Beast applied"])
        self.assertEqual(env["DBUS_SESSION_BUS_ADDRESS"], "unix:path=/run/user/1000/bus")

    def test_it_replaces_the_last_one(self):
        argv, _ = notify.command("x", "why", 1000, 42, as_root=False)
        self.assertEqual(argv[0], "/usr/bin/notify-send")
        self.assertEqual(argv[argv.index("-r") + 1], "42")
        self.assertEqual(argv[-3:], ["--", "x", "why"])

    def test_no_session_no_command(self):
        self.assertIsNone(notify.command("x", "", None, None, as_root=True))
        self.assertIsNone(notify.command("x", "", 4242, None, as_root=True))

    def test_the_suite_shows_nothing(self):
        with mock.patch.object(notify.threading, "Thread") as t:
            notify.notify("x")
        t.assert_not_called()


if __name__ == "__main__":
    unittest.main()
