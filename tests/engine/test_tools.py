"""The tools a preset runs (hydroc.performance.tools): only those
config/app.yaml lists, from where only root can change them, with the
arguments split but never given to a shell."""

import os
import tempfile
import unittest
from unittest import mock

from hydroc.performance import tools
from hydroc.performance.models import Tool

ECHO = Tool("Echo", ("/nonexistent/echo", "/usr/bin/echo"), ("fixed",))
FALSE = Tool("False", ("/usr/bin/false",))
LISTED = {"cpu": (FALSE,), "gpu": (ECHO,)}


def listed(test: unittest.TestCase, whitelist=None) -> None:
    p = mock.patch.object(tools, "supported", return_value=LISTED if whitelist is None else whitelist)
    p.start()
    test.addCleanup(p.stop)


class Config(unittest.TestCase):
    def tearDown(self):
        tools.supported.cache_clear()

    def test_the_apps_own_lists_lact_for_the_gpu_and_nothing_for_the_cpu(self):
        got = tools.supported()
        self.assertEqual(got["cpu"], ())
        self.assertEqual([t.name for t in got["gpu"]], ["LACT"])
        self.assertEqual(got["gpu"][0].args, ("cli",))
        self.assertTrue(all(os.path.isabs(p) for p in got["gpu"][0].paths))

    def test_a_file_that_isnt_valid_lists_none(self):
        with tempfile.TemporaryDirectory() as d:
            for body in ("cpu: {supported_tools: []}\n",                       # no gpu
                         "cpu: {supported_tools: []}\ngpu: {supported_tools: "
                         "[{name: X, paths: [relative/x], args: []}]}\n",      # not absolute
                         "cpu: [\n"):                                          # not YAML
                path = os.path.join(d, "app.yaml")
                with open(path, "w") as fh:
                    fh.write(body)
                tools.supported.cache_clear()
                with self.assertLogs(tools.log, "ERROR"):
                    self.assertEqual(tools.supported(path), {})


class Check(unittest.TestCase):
    def setUp(self):
        listed(self)

    def test_a_listed_tool_with_its_arguments(self):
        self.assertEqual(tools.check("gpu_tool", {"name": "Echo", "args": " a 'b c' "}),
                         {"name": "Echo", "args": "a 'b c'"})
        self.assertEqual(tools.check("gpu_tool", {"name": "Echo"}), {"name": "Echo", "args": ""})
        self.assertIsNone(tools.check("gpu_tool", None))

    def test_only_a_tool_listed_for_that_part(self):
        for key, raw in (("gpu_tool", {"name": "False"}), ("cpu_tool", {"name": "Echo"}),
                         ("gpu_tool", {"name": "/bin/sh"}), ("gpu_tool", "Echo"),
                         ("gpu_tool", {"name": "Echo", "args": ["a"]})):
            with self.subTest(key=key, raw=raw), self.assertRaises(tools.ToolError):
                tools.check(key, raw)

    def test_arguments_are_one_line_that_splits(self):
        for args in ('"open', "a\nb", "a\0b", "x" * (tools.MAX_ARGS + 1)):
            with self.subTest(args=args[:10]), self.assertRaises(tools.ToolError):
                tools.check("gpu_tool", {"name": "Echo", "args": args})

    def test_wanted_skips_what_is_off_or_not_listed(self):
        desired = {"cpu_tool_system": False, "cpu_tool": {"name": "Sh"},
                   "gpu_tool_system": False, "gpu_tool": {"name": "Echo", "args": "x"}}
        with self.assertLogs(tools.log, "WARNING"):
            self.assertEqual(tools.wanted(desired), [("gpu_tool", {"name": "Echo", "args": "x"})])
        self.assertEqual(tools.wanted({**desired, "gpu_tool_system": True,
                                       "cpu_tool_system": True}), [])


class Trusted(unittest.TestCase):
    def test_a_system_program_is(self):
        self.assertIsNone(tools._untrusted("/usr/bin/echo"))

    def test_one_anyone_but_root_can_change_isnt(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "lact")
            with open(path, "w") as fh:
                fh.write("#!/bin/sh\n")
            os.chmod(path, 0o755)
            self.assertIsNotNone(tools._untrusted(path))
            link = os.path.join(d, "echo")
            os.symlink("/usr/bin/echo", link)         # the link's directory is ours
            self.assertIsNotNone(tools._untrusted(link))

    def test_not_a_file_isnt(self):
        self.assertIsNotNone(tools._untrusted("/usr/bin"))

    def test_only_installed_ones_are_offered(self):
        listed(self, {"cpu": (Tool("Gone", ("/nonexistent/x",)),), "gpu": (ECHO,)})
        self.assertEqual(tools.offered(), {"cpu": [], "gpu": ["Echo"]})


class Run(unittest.TestCase):
    def setUp(self):
        listed(self)

    def test_the_fixed_arguments_then_the_users_never_through_a_shell(self):
        with self.assertLogs(tools.log, "INFO") as logs:
            ch = tools.run("gpu_tool", {"name": "Echo", "args": "a '$(id)'; b"})
        self.assertTrue(ch.ok, ch.error)
        self.assertEqual(ch.now, "Echo a '$(id)'; b")
        self.assertIn("gpu_tool out: fixed a $(id); b", "\n".join(logs.output))

    def test_a_failure_says_its_exit(self):
        ch = tools.run("cpu_tool", {"name": "False", "args": ""})
        self.assertFalse(ch.ok)
        self.assertEqual(ch.error, "exit 1")

    def test_one_not_installed_where_only_root_can_change_it_isnt_run(self):
        with mock.patch.object(tools, "_untrusted", return_value="no"), \
                mock.patch.object(tools.subprocess, "run") as run:
            ch = tools.run("gpu_tool", {"name": "Echo", "args": ""})
        self.assertFalse(ch.ok)
        run.assert_not_called()

    def test_a_dry_run_runs_nothing(self):
        with mock.patch.object(tools.subprocess, "run") as run:
            self.assertTrue(tools.run("gpu_tool", {"name": "Echo", "args": ""}, dry_run=True).ok)
        run.assert_not_called()

    def test_run_all_runs_each_in_order(self):
        desired = {"cpu_tool_system": False, "cpu_tool": {"name": "False"},
                   "gpu_tool_system": False, "gpu_tool": {"name": "Echo", "args": ""}}
        with self.assertLogs(tools.log, "INFO"):
            got = tools.run_all(desired)
        self.assertEqual([(c.setting, c.ok) for c in got], [("cpu_tool", False), ("gpu_tool", True)])


class DropScripts(unittest.TestCase):
    def test_the_scripts_tools_replaced_are_dropped_everywhere(self):
        profile = {"cpu_script_system": False, "cpu_script": "x", "gpu_script_system": True,
                   "native_mode": "quiet",
                   "presets": [{"id": "user-a", "cooling": {"air": {"gpu_script": "y",
                                                                    "cpu_power_w": {"a": 1}}}},
                               {"id": "user-b", "cpu_script": "z"}]}
        self.assertEqual(tools.drop_scripts(profile), {
            "native_mode": "quiet",
            "presets": [{"id": "user-a", "cooling": {"air": {"cpu_power_w": {"a": 1}}}},
                        {"id": "user-b"}]})

    def test_a_profile_without_any_is_the_same_one(self):
        profile = {"native_mode": "quiet", "presets": [{"id": "user-a"}]}
        self.assertIs(tools.drop_scripts(profile), profile)


if __name__ == "__main__":
    unittest.main()
