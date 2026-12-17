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
        self.assertEqual(tools.check("gpu_tools", [{"name": "Echo", "args": " a 'b c' "},
                                                   {"name": "Echo"}]),
                         [{"name": "Echo", "args": "a 'b c'"}, {"name": "Echo", "args": ""}])
        self.assertIsNone(tools.check("gpu_tools", None))
        self.assertIsNone(tools.check("gpu_tools", []))

    def test_a_list_of_at_most_a_few(self):
        for raw in ({"name": "Echo"}, [{"name": "Echo"}] * (tools.MAX_TOOLS + 1)):
            with self.subTest(raw=str(raw)[:30]), self.assertRaises(tools.ToolError):
                tools.check("gpu_tools", raw)

    def test_only_a_tool_listed_for_that_part(self):
        for key, raw in (("gpu_tools", {"name": "False"}), ("cpu_tools", {"name": "Echo"}),
                         ("gpu_tools", {"name": "/bin/sh"}), ("gpu_tools", "Echo"),
                         ("gpu_tools", {"name": "Echo", "args": ["a"]})):
            with self.subTest(key=key, raw=raw), self.assertRaises(tools.ToolError):
                tools.check_one(key, raw)

    def test_arguments_are_one_line_that_splits(self):
        for args in ('"open', "a\nb", "a\0b", "x" * (tools.MAX_ARGS + 1)):
            with self.subTest(args=args[:10]), self.assertRaises(tools.ToolError):
                tools.check_one("gpu_tools", {"name": "Echo", "args": args})

    def test_wanted_skips_what_is_off_or_not_listed(self):
        desired = {"cpu_tools_system": False, "cpu_tools": [{"name": "False"}, {"name": "Sh"}],
                   "gpu_tools_system": False,
                   "gpu_tools": [{"name": "Echo", "args": "x"}, {"name": "Echo", "args": "y"}]}
        with self.assertLogs(tools.log, "WARNING"):          # the CPU's list: none of it
            self.assertEqual(tools.wanted(desired), [("gpu_tools", {"name": "Echo", "args": "x"}),
                                                     ("gpu_tools", {"name": "Echo", "args": "y"})])
        self.assertEqual(tools.wanted({**desired, "gpu_tools_system": True,
                                       "cpu_tools_system": True}), [])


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
            ch = tools.run("gpu_tools", {"name": "Echo", "args": "a '$(id)'; b"})
        self.assertTrue(ch.ok, ch.error)
        self.assertEqual(ch.change().now, "Echo a '$(id)'; b")
        self.assertIn("gpu_tools out: fixed a $(id); b", "\n".join(logs.output))

    def test_a_failure_says_its_exit(self):
        ch = tools.run("cpu_tools", {"name": "False", "args": ""})
        self.assertFalse(ch.ok)
        self.assertEqual((ch.error, ch.said), ("exit 1", "exit 1"))

    def test_a_failure_keeps_what_the_program_said(self):
        listed(self, {"cpu": (), "gpu": (Tool("Sh", ("/usr/bin/sh",), ("-c",)),)})
        script = "echo fine; for i in $(seq 1 30); do echo line $i >&2; done; exit 3"
        with self.assertLogs(tools.log, "INFO"):
            ch = tools.run("gpu_tools", {"name": "Sh", "args": f"'{script}'"})
        self.assertEqual(ch.error, "exit 3")          # what it wrote: only in `said`
        said = ch.said.splitlines()
        self.assertEqual(said[0], "exit 3")
        self.assertEqual(said[1:], [f"line {i}" for i in range(11, 31)])   # the last 20
        listed(self, {"cpu": (), "gpu": (Tool("Sh", ("/usr/bin/sh",), ("-c",)),)})
        with self.assertLogs(tools.log, "INFO"):
            ch = tools.run("gpu_tools", {"name": "Sh", "args": "'echo only out; exit 2'"})
        self.assertEqual(ch.said, "exit 2\nonly out")             # no stderr: stdout

    def test_one_not_installed_where_only_root_can_change_it_isnt_run(self):
        with mock.patch.object(tools, "_untrusted", return_value="no"), \
                mock.patch.object(tools.subprocess, "run") as run:
            ch = tools.run("gpu_tools", {"name": "Echo", "args": ""})
        self.assertFalse(ch.ok)
        run.assert_not_called()

    def test_a_dry_run_runs_nothing(self):
        with mock.patch.object(tools.subprocess, "run") as run:
            self.assertTrue(tools.run("gpu_tools", {"name": "Echo", "args": ""}, dry_run=True).ok)
        run.assert_not_called()

    def test_run_all_runs_each_in_order(self):
        desired = {"cpu_tools_system": False, "cpu_tools": [{"name": "False"}],
                   "gpu_tools_system": False, "gpu_tools": [{"name": "Echo", "args": ""}]}
        with self.assertLogs(tools.log, "INFO"):
            got = tools.ToolRuns().run_all(desired)
        self.assertEqual([(c.setting, c.ok) for c in got], [("cpu_tools", False), ("gpu_tools", True)])

    def test_how_each_last_went_is_kept_until_its_part_is_applied_again(self):
        runs = tools.ToolRuns()
        two = {"cpu_tools_system": False, "cpu_tools": [{"name": "False"}, {"name": "False", "args": "x"}]}
        runs.run_all(two)
        self.assertEqual(runs.last(), {"cpu_tools": [
            {"name": "False", "args": "", "ok": False, "said": "exit 1"},
            {"name": "False", "args": "x", "ok": False, "said": "exit 1"}]})
        runs.run_all({"native_mode": "even"})                   # says nothing of tools
        self.assertEqual(len(runs.last()["cpu_tools"]), 2)
        runs.run_all({**two, "cpu_tools": [{"name": "False"}]}, dry_run=True)
        self.assertEqual(len(runs.last()["cpu_tools"]), 2)      # a dry run keeps it
        runs.run_all({"cpu_tools_system": True})
        self.assertEqual(runs.last(), {})


class Upgrade(unittest.TestCase):
    def test_the_scripts_tools_replaced_are_dropped_everywhere(self):
        profile = {"cpu_script_system": False, "cpu_script": "x", "gpu_script_system": True,
                   "native_mode": "quiet",
                   "presets": [{"id": "user-a", "cooling": {"air": {"gpu_script": "y",
                                                                    "cpu_power_w": {"a": 1}}}},
                               {"id": "user-b", "cpu_script": "z"}]}
        self.assertEqual(tools.upgrade(profile), {
            "native_mode": "quiet",
            "presets": [{"id": "user-a", "cooling": {"air": {"cpu_power_w": {"a": 1}}}},
                        {"id": "user-b"}]})

    def test_a_parts_one_tool_becomes_its_list(self):
        one = {"name": "LACT", "args": "profile set A"}
        profile = {"gpu_tool_system": False, "gpu_tool": one, "cpu_tool_system": True,
                   "presets": [{"id": "user-a", "cooling": {"air": {"gpu_tool": one}}}]}
        self.assertEqual(tools.upgrade(profile), {
            "gpu_tools_system": False, "gpu_tools": [one], "cpu_tools_system": True,
            "presets": [{"id": "user-a", "cooling": {"air": {"gpu_tools": [one]}}}]})

    def test_a_profile_as_kept_now_is_the_same_one(self):
        profile = {"native_mode": "quiet", "gpu_tools_system": True, "presets": [{"id": "user-a"}]}
        self.assertIs(tools.upgrade(profile), profile)


if __name__ == "__main__":
    unittest.main()
