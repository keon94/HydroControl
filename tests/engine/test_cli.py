# SPDX-License-Identifier: MIT
"""The command line (hydroc/cli), on Typer: its commands, their exit
statuses, and what each refuses. The hardware is a stand-in; nothing here
reads or writes the machine."""

import json
import os
import tempfile
import unittest
from unittest import mock

from typer.testing import CliRunner

from hydroc.cli import app as cli_app
from hydroc.cli import hardware, locks

APP = cli_app.build()


def run(*args: str):
    return CliRunner().invoke(APP, list(args))


class FakeHardware:
    def __init__(self, *, drift: dict | None = None):
        self._drift = drift or {}

    def status(self) -> dict:
        return {"driver_loaded": True, "ec_available": True, "ec_error": None}

    def read_state(self) -> dict:
        return {"fn_lock": False, "charge_profile": "balanced"}

    def drift(self, _profile) -> dict:
        return self._drift


class Commands(unittest.TestCase):

    def test_every_command_is_in_the_help(self):
        got = run("--help")
        self.assertEqual(got.exit_code, 0)
        for name in [*cli_app.COMMANDS, *cli_app.GROUPS]:
            self.assertIn(name, got.output)

    def test_state_as_text_or_json(self):
        with mock.patch.object(hardware, "Hardware", FakeHardware):
            text, as_json = run("state"), run("state", "--json")
        self.assertIn("charge_profile  balanced", text.output)
        self.assertEqual(json.loads(as_json.output)["charge_profile"], "balanced")

    def test_drift_exits_1_when_the_hardware_differs(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "profile.json")
            with open(path, "w") as fh:
                json.dump({"fn_lock": True}, fh)
            with mock.patch.object(hardware, "Hardware", FakeHardware):
                same = run("drift", "-p", path)
            with mock.patch.object(hardware, "Hardware", lambda: FakeHardware(
                    drift={"fn_lock": {"desired": True, "actual": False}})):
                differs = run("drift", "--profile", path)
        self.assertEqual((same.exit_code, same.output.strip()), (0, f"in sync with {path}"))
        self.assertEqual(differs.exit_code, 1)
        self.assertIn("fn_lock: want True, hardware has False", differs.output)


class Refusals(unittest.TestCase):

    def test_apply_needs_root_unless_a_dry_run(self):
        with mock.patch.object(hardware.os, "geteuid", return_value=1000):
            got = run("apply")
        self.assertEqual(got.exit_code, 1)
        self.assertIn("apply needs root (or use --dry-run)", got.output)

    def test_a_lock_alone_is_a_usage_error(self):
        got = run("locks", "num")
        self.assertEqual(got.exit_code, 1)
        self.assertIn("usage: locks [num|caps on|off|default]", got.output)

    def test_an_unknown_lock_or_setting_is_refused_by_name(self):
        self.assertEqual(run("locks", "scroll", "on").exit_code, 2)
        self.assertEqual(run("locks", "num", "maybe").exit_code, 2)
        self.assertEqual([lock.value for lock in locks.Lock], ["num", "caps"])

    def test_setting_a_lock_needs_root(self):
        with mock.patch.object(locks.os, "geteuid", return_value=1000):
            got = run("locks", "caps", "on")
        self.assertEqual(got.exit_code, 1)
        self.assertIn("needs root", got.output)

    def test_an_unknown_command_or_option(self):
        self.assertEqual(run("nonsense").exit_code, 2)
        self.assertEqual(run("status", "--dry-run").exit_code, 2)


class Icc(unittest.TestCase):

    def test_alone_it_is_status(self):
        from hydroc.display import colorprofile
        st = {"panel": None, "error": "no panel here", "stored": None}
        with mock.patch.object(colorprofile, "status", return_value=st):
            alone, named = run("icc"), run("icc", "status")
        self.assertEqual((alone.exit_code, named.exit_code), (1, 1))
        self.assertIn("no panel here", alone.output)


class Display(unittest.TestCase):

    def test_a_word_that_is_no_setting_is_refused(self):
        got = run("display", "sepia")
        self.assertEqual(got.exit_code, 1)
        self.assertIn("'sepia' is not a mode", got.output)


class ProfileFile(unittest.TestCase):
    """export and import, against a JSON file standing in for the store."""

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.kept = os.path.join(d.name, "kept.json")
        self.file = os.path.join(d.name, "backup.json")

    def write(self, path: str, text: str) -> None:
        with open(path, "w") as fh:
            fh.write(text)

    def test_export_writes_the_saved_profile(self):
        self.write(self.kept, json.dumps({"fn_lock": True}))
        got = run("profile", "export", self.file, "-p", self.kept)
        self.assertEqual(got.exit_code, 0, got.output)
        with open(self.file) as fh:
            self.assertEqual(json.load(fh), {"fn_lock": True})
        out = run("profile", "export", "-p", self.kept)
        self.assertEqual(json.loads(out.output), {"fn_lock": True})

    def test_import_replaces_the_saved_profile(self):
        self.write(self.kept, json.dumps({"fn_lock": True}))
        self.write(self.file, json.dumps({"fn_lock": False}))
        got = run("profile", "import", self.file, "-p", self.kept)
        self.assertEqual(got.exit_code, 0, got.output)
        with open(self.kept) as fh:
            self.assertEqual(json.load(fh), {"fn_lock": False})

    def test_import_refuses_what_isnt_a_profile(self):
        self.write(self.kept, json.dumps({"fn_lock": True}))
        for bad in ("{not json", "[1, 2]", "{}"):
            self.write(self.file, bad)
            got = run("profile", "import", self.file, "-p", self.kept)
            self.assertEqual(got.exit_code, 1, bad)
        self.assertEqual(run("profile", "import", self.file + "x", "-p", self.kept).exit_code, 1)
        with open(self.kept) as fh:
            self.assertEqual(json.load(fh), {"fn_lock": True})


if __name__ == "__main__":
    unittest.main()
