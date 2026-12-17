# SPDX-License-Identifier: MIT
"""The app's own settings (config/app.yaml), the same on every machine.

Read and checked against config/schema/app.yaml once per path. Each part
that uses a section of it decides what it does if the file is wrong.
"""

from __future__ import annotations

import functools
import os

from vendors.loader import CONFIG_DIR, load_checked

APP_CONFIG = os.path.join(CONFIG_DIR, "app.yaml")
APP_SCHEMA = os.path.join(CONFIG_DIR, "schema", "app.yaml")


@functools.cache
def load(path: str = APP_CONFIG, schema: str = APP_SCHEMA) -> dict:
    """config/app.yaml, checked. Raises vendors.loader.ConfigError."""
    return load_checked(path, schema)
