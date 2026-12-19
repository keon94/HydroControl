# SPDX-License-Identifier: MIT
"""
engine.server.routes — the daemon's routes, a module per part of the machine.
"""

from engine.server.routes import (battery, desk, dock, events, fans, lighting, logstream,
                                  performance, system)

ROUTERS = tuple(m.routes for m in (system, events, logstream, performance, fans, lighting,
                                   battery, dock, desk))
