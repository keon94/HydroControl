# SPDX-License-Identifier: MIT
"""The engine reaches vendors/ through vendors.loader and vendors.protocols,
and the records they hand back (vendors.models), only
(docs/declarative-vendors.md, "The engine"). Everything that knows a machine
stays behind those. vendors.compat knows nothing of machines: it fills in
what older Pythons lack.

One exception, until the migration ends: hydroc/core/ec.py re-exports the Uniwill
transport for the probe scripts that import hydroc.core.ec.
"""

import ast
import os
import unittest

from tests import REPO_ROOT

ALLOWED = {"vendors", "vendors.loader", "vendors.protocols", "vendors.models",
           "vendors.compat"}
SHIM = {os.path.join("hydroc", "core", "ec.py"): {"vendors.chassis.uniwill.ec"}}


def vendor_imports(path: str) -> set[str]:
    with open(path, encoding="utf-8") as fh:
        tree = ast.parse(fh.read(), path)
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names if a.name.split(".")[0] == "vendors"}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module \
                and node.module.split(".")[0] == "vendors":
            if node.module == "vendors":
                found |= {f"vendors.{a.name}" for a in node.names}
            else:
                found.add(node.module)
    return found


class Boundary(unittest.TestCase):

    def test_hydroc_imports_only_the_loader_and_the_protocols(self):
        bad = []
        for top, _dirs, files in os.walk(os.path.join(REPO_ROOT, "hydroc")):
            for name in files:
                if not name.endswith(".py"):
                    continue
                path = os.path.join(top, name)
                rel = os.path.relpath(path, REPO_ROOT)
                extra = vendor_imports(path) - ALLOWED - SHIM.get(rel, set())
                if extra:
                    bad.append(f"{rel}: {', '.join(sorted(extra))}")
        self.assertEqual(bad, [])

    def test_ui_imports_no_machine_knowledge(self):
        """The interfaces are clients of the daemon: what a machine is reaches
        them through hydroc, never from vendors/ directly. vendors.compat,
        which knows no machine, is the exception."""
        bad = []
        for top, _dirs, files in os.walk(os.path.join(REPO_ROOT, "ui")):
            for name in files:
                if name.endswith(".py"):
                    path = os.path.join(top, name)
                    if vendor_imports(path) - {"vendors.compat"}:
                        bad.append(os.path.relpath(path, REPO_ROOT))
        self.assertEqual(bad, [])

    def test_the_check_sees_each_form(self):
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as fh:
            fh.write("import vendors.chassis.uniwill.ec\n"
                     "from vendors.generic import uefi\n"
                     "from vendors import loader, chassis\n"
                     "from . import vendors\n")
        self.addCleanup(os.unlink, fh.name)
        self.assertEqual(vendor_imports(fh.name),
                         {"vendors.chassis.uniwill.ec", "vendors.generic",
                          "vendors.loader", "vendors.chassis"})


if __name__ == "__main__":
    unittest.main()
