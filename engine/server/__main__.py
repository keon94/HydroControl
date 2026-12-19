# SPDX-License-Identifier: MIT
"""`python3 -m engine.server`: the daemon (engine.server.main)."""

import sys

from engine.server.main import main

sys.exit(main())
