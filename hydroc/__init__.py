# SPDX-License-Identifier: MIT
"""hydroc — the engine: laptop hardware control that knows no machine.

What this machine is, and how its hardware is reached, comes from vendors/
through hydroc.core.machine.
"""
__version__ = "0.1.0"

import logging as _logging

# The daemons log through hydroc.support.logs.setup(). Anything else that
# imports the engine (the CLI, tests) stays quiet unless it asks: the
# library convention, so a warning a test provokes on purpose isn't printed.
_logging.getLogger("hydroc").addHandler(_logging.NullHandler())
