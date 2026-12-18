# SPDX-License-Identifier: MIT
"""Files the service keeps, written whole or not at all.

The service writes its files while something else may be reading them:
an open window polling the profile as a power change saves it. Each is
written beside itself and moved over itself, so a reader finds the old
file or the new one, never an empty or half-written one.
"""

from __future__ import annotations

import json
import os
import stat
import tempfile

NEW_FILE_MODE = 0o644     # what open() makes under the usual umask


def write_json(path: str, data, *, indent: int | None = 2) -> str:
    """Write `data` to `path` as JSON, atomically, keeping the permissions
    of the file it replaces. Raises OSError; nothing is left behind then.
    Returns the path."""
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, exist_ok=True)
    mode = stat.S_IMODE(os.stat(path).st_mode) if os.path.exists(path) else NEW_FILE_MODE
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=f".{os.path.basename(path)}.",
                               suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as fh:
            json.dump(data, fh, indent=indent)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise
    return path
