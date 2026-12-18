# SPDX-License-Identifier: MIT
"""CI has to keep testing what the project claims to support.

Two numbers describe the floor -- requires-python in pyproject.toml and the
lowest entry in the workflow matrix -- and nothing connects them. Raise one
and CI either tests a version the project disowns or stops testing the oldest
one it promises. Both failures are silent and both are found by a user.

These parse the files as text rather than importing a YAML or TOML library:
the checks are simple, and they hold even where the two dependencies are
missing.
"""

from tests import REPO_ROOT
import os
import re
import unittest

_ROOT = REPO_ROOT


def read(name):
    with open(os.path.join(_ROOT, name), encoding="utf-8") as fh:
        return fh.read()


class FloorTest(unittest.TestCase):

    def setUp(self):
        self.toml = read("pyproject.toml")
        self.yml = read(os.path.join(".github", "workflows", "ci.yml"))

    def matrix(self):
        m = re.search(r'python:\s*\[([^\]]+)\]', self.yml)
        self.assertIsNotNone(m, "no python matrix in the workflow")
        return [v.strip().strip('"\'') for v in m.group(1).split(",")]

    @staticmethod
    def key(v):
        return tuple(int(p) for p in v.split("."))

    def test_the_matrix_floor_matches_requires_python(self):
        m = re.search(r'requires-python\s*=\s*">=\s*([0-9.]+)"', self.toml)
        self.assertIsNotNone(m, "pyproject declares no requires-python")
        self.assertEqual(min(self.matrix(), key=self.key), m.group(1),
                         "the workflow does not test the oldest version "
                         "pyproject promises")

    def test_the_matrix_is_sorted_and_unique(self):
        got = self.matrix()
        self.assertEqual(got, sorted(set(got), key=self.key))

    def test_the_eight_dependencies_and_no_more(self):
        """The daemon runs as root at boot, and every dependency is something
        that can fail to import there. Eight are allowed: to read and check
        the machine data in config/ (docs/declarative-vendors.md), PyYAML,
        jsonschema, and natsort to compare firmware versions; FastAPI and
        uvicorn, the daemon's HTTP server, and pydantic, FastAPI's own, which
        the API's models are written on; Typer, the command line's (the
        daemon never imports it); PyGObject, the tray's and the window's.
        A ninth appearing here means someone should ask why."""
        deps = re.search(r'^dependencies = \[(.*?)\]', self.toml, re.S | re.M)
        self.assertIsNotNone(deps, "pyproject.toml has no dependencies")
        self.assertEqual(re.findall(r'"([^"]+)"', deps.group(1)),
                         ["PyYAML", "jsonschema>=4.18", "natsort>=8", "fastapi>=0.132",
                          "uvicorn>=0.30", "typer>=0.12", "pygobject>=3.58.2", "pydantic>=2.14.4"])
        lock = read("uv.lock")
        m = re.search(r'name = "hydrocontrol"\n.*?dependencies = \[(.*?)\]', lock, re.S)
        self.assertIsNotNone(m, "uv.lock has no entry for the project")
        self.assertEqual(sorted(set(re.findall(r'name = "([^"]+)"', m.group(1)))),
                         ["fastapi", "jsonschema", "natsort", "pydantic", "pygobject", "pyyaml",
                          "typer", "uvicorn"])

    def test_only_the_command_line_imports_typer(self):
        """The daemon, the window and the tray start without it."""
        found = []
        for top in ("hydroc", "vendors", "desktop", "api", "install"):
            for dirpath, _dirs, files in os.walk(os.path.join(_ROOT, top)):
                for name in files:
                    path = os.path.relpath(os.path.join(dirpath, name), _ROOT)
                    if name.endswith(".py") and re.search(
                            r"^\s*(import|from)\s+typer\b", read(path), re.M):
                        found.append(path)
        self.assertTrue(found)
        self.assertEqual([p for p in found if not p.startswith(os.path.join("hydroc", "cli"))], [])

    def test_ci_tests_what_the_lock_says(self):
        """uv manages the dependencies; pip appearing means something is
        installed past the lock."""
        self.assertNotIn("pip install", self.yml)
        self.assertIn("uv run --locked", self.yml)

    def test_only_the_loader_imports_them(self):
        """So that without them the daemon still starts, and the loader
        reports the machine unidentified instead. natsort is checked there
        too, and imported by the version ranges only when one is compared."""
        found = []
        for top in ("hydroc", "vendors", "desktop", "api"):
            for dirpath, _dirs, files in os.walk(os.path.join(_ROOT, top)):
                for name in files:
                    if not name.endswith(".py"):
                        continue
                    path = os.path.join(dirpath, name)
                    with open(path, encoding="utf-8") as fh:
                        text = fh.read()
                    if re.search(r"^(import|from)\s+(yaml|jsonschema|referencing|natsort)\b",
                                 text, re.M) or \
                            re.search(r"^\s*(import|from)\s+(yaml|jsonschema|referencing)\b",
                                      text, re.M):
                        found.append(os.path.relpath(path, _ROOT))
        self.assertEqual(found, [os.path.join("vendors", "loader.py")])

    def test_the_workflow_runs_the_command_that_works(self):
        self.assertIn("unittest discover -s tests -t .", self.yml)

    def test_the_blob_guard_covers_the_extension_that_got_through(self):
        """The near miss was a .zip whose name the gitignore pattern did not
        match. The extensions inside it are what this catches."""
        for ext in ("eluk", "rom", "bin"):
            self.assertIn(ext, self.yml.lower())


class GitignoreTest(unittest.TestCase):

    def test_no_duplicate_patterns(self):
        seen, dupes = set(), []
        for ln in read(".gitignore").splitlines():
            p = ln.strip()
            if not p or p.startswith("#"):
                continue
            if p in seen:
                dupes.append(p)
            seen.add(p)
        self.assertEqual(dupes, [], f"duplicated: {dupes}")

    def test_vendor_firmware_is_ignored(self):
        g = read(".gitignore")
        for pat in ("*.ELUK", "*_EC_[0-9]*.zip"):
            self.assertIn(pat, g)


if __name__ == "__main__":
    unittest.main()
