# SPDX-License-Identifier: MIT

# The suite must not depend on the machine it runs on. Without this, running
# it on a HYDROC-16 G2 would detect the real G2 (and read its EC). Pinned
# unidentified, the engine writes nothing; tests about a machine pin their
# own (tests/engine/stub_machine.py) or fake one whole and unpin
# (tests/machines/fake_machine.py).
import os as _os

from engine.core import machine as _machine

# The repository root, for tests that read files in it. One definition, so
# moving a test between tests/ui, tests/machines, ... never changes it.
REPO_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))


def load_script(relpath: str):
    """A script under tools/ as a module, by its path from the repository
    root. The scripts aren't a package, and the ones in tools/diagnostics/
    share names with nothing, so each is loaded from its file."""
    import importlib.util
    path = _os.path.join(REPO_ROOT, relpath)
    name = _os.path.splitext(_os.path.basename(path))[0]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

_machine.pin(_machine.UNIDENTIFIED)

# Likewise, nothing the suite does pops up on the desktop it runs on. Tests
# about notifications call notify.command, or turn this back on.
from engine.support import notify as _notify  # noqa: E402
_notify.ENABLED = False
