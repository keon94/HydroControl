# SPDX-License-Identifier: MIT
"""
hydroc.server.routes — the daemon's routes, a module per part of the machine.
"""

from hydroc.server.routes import (battery, desk, dock, fans, lighting, logstream,
                                  performance, system)

ROUTERS = tuple(m.routes for m in (system, logstream, performance, fans, lighting,
                                   battery, dock, desk))
