# SPDX-License-Identifier: MIT
"""The user's CPU and GPU scripts (hydroc.performance.scripts): what is
one, which run, and what a run says. Through presets and the apply: in
test_presets.Scripts."""

import os
import tempfile
import unittest
from unittest import mock

from hydroc.performance import scripts


class Check(unittest.TestCase):

    def test_text_is_kept_and_blank_is_none(self):
        self.assertEqual(scripts.check("lact --x\n"), "lact --x\n")
        self.assertIsNone(scripts.check("  \n\t"))
        self.assertIsNone(scripts.check(None))

    def test_what_isnt_a_script_is_refused(self):
        for bad in (3, ["echo"], "a\0b", "x" * (scripts.MAX_CHARS + 1)):
            with self.subTest(bad=str(bad)[:20]), self.assertRaises(scripts.ScriptError):
                scripts.check(bad)


class Wanted(unittest.TestCase):

    def test_only_those_switched_on_with_text_in_order(self):
        desired = {"gpu_script_system": False, "gpu_script": "g",
                   "cpu_script_system": False, "cpu_script": "c"}
        self.assertEqual(scripts.wanted(desired), [("cpu_script", "c"), ("gpu_script", "g")])

    def test_off_blank_unsaid_or_bad_runs_nothing(self):
        for desired in ({"cpu_script_system": True, "cpu_script": "c"},
                        {"cpu_script_system": False, "cpu_script": " "},
                        {"cpu_script": "c"},
                        {"cpu_script_system": False, "cpu_script": 7}):
            with self.subTest(desired=desired):
                self.assertEqual(scripts.wanted(desired), [])


class Run(unittest.TestCase):

    def test_exit_zero_is_ok(self):
        ch = scripts.run("cpu_script", "echo fine")
        self.assertTrue(ch.ok, ch)
        self.assertIn("1 line(s)", ch.now)

    def test_a_failure_says_its_status_and_last_error_line(self):
        ch = scripts.run("gpu_script", "echo one >&2\necho two >&2\nexit 3")
        self.assertFalse(ch.ok)
        self.assertEqual(ch.error, "exit 3: two")

    def test_one_that_runs_too_long_is_stopped(self):
        with mock.patch.object(scripts, "TIMEOUT_S", 0.2):
            ch = scripts.run("cpu_script", "sleep 5")
        self.assertFalse(ch.ok)
        self.assertIn("stopped after", ch.error)

    def test_a_dry_run_runs_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            mark = os.path.join(d, "ran")
            ch = scripts.run("cpu_script", f"touch {mark}", dry_run=True)
            self.assertTrue(ch.ok)
            self.assertFalse(os.path.exists(mark))

    def test_one_failing_doesnt_stop_the_next(self):
        got = scripts.run_all({"cpu_script_system": False, "cpu_script": "exit 1",
                               "gpu_script_system": False, "gpu_script": "true"})
        self.assertEqual([(c.setting, c.ok) for c in got],
                         [("cpu_script", False), ("gpu_script", True)])


if __name__ == "__main__":
    unittest.main()
