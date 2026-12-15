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

_model.pin(_model.G1)
