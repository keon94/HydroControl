# SPDX-License-Identifier: MIT
"""No threading.Thread subclass assigns a name Thread already uses.

`self._started = False` in the token keeper broke the daemon at start(),
and `self._stop = Event()` broke join() on Python 3.11, where _stop is a
method. Which private names Thread uses differs between versions, so every
name a running Python's Thread has is off limits, on every version tested.
"""

import ast
import os
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TREES = ("hydroc", "desktop", "api", "vendors", "install")
# Thread's names on the versions this runs on, plus the ones it has had.
TAKEN = set(dir(threading.Thread)) | set(vars(threading.Thread())) | {
    "_started", "_stop", "_is_stopped", "_tstate_lock", "_handle", "_target",
    "_args", "_kwargs", "_name", "_daemonic", "_ident", "_native_id",
    "_initialized", "_stderr", "_invoke_excepthook", "_os_thread_handle"}


def _thread_classes(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and any(
                ast.unparse(b) in ("threading.Thread", "Thread") for b in node.bases):
            yield node


class ThreadAttrsTest(unittest.TestCase):

    def test_no_thread_subclass_shadows_thread(self):
        found, bad = 0, []
        for top in TREES:
            for d, _, files in os.walk(os.path.join(ROOT, top)):
                for f in files:
                    if not f.endswith(".py"):
                        continue
                    path = os.path.join(d, f)
                    with open(path, encoding="utf-8") as fh:
                        tree = ast.parse(fh.read(), path)
                    for cls in _thread_classes(tree):
                        found += 1
                        for node in ast.walk(cls):
                            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                                targets = node.targets if isinstance(node, ast.Assign) \
                                    else [node.target]
                                for t in targets:
                                    if isinstance(t, ast.Attribute) and \
                                            isinstance(t.value, ast.Name) and \
                                            t.value.id == "self" and t.attr in TAKEN:
                                        bad.append(f"{os.path.relpath(path, ROOT)}:"
                                                   f"{node.lineno} {cls.name}.{t.attr}")
        self.assertGreater(found, 2)
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
