# SPDX-License-Identifier: MIT

# The suite must not depend on the machine it runs on. Without this, running
# it on a HYDROC-16 G2 would detect a G2 from real DMI and every G1 test that
# reaches EC.write() would be refused. Tests about detection itself call
# model.detect() with their own DMI, or pin a different model and unpin.
import os as _os

from hydroc import model as _model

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

_model.pin(_model.G1)
