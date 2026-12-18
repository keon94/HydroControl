# SPDX-License-Identifier: MIT
"""Where the app keeps what it must remember across boots."""

import os

STATE_DIR = "/var/lib/hydroc"
# The machine's store (hydroc.storage.stores): written by the service as
# root, readable by all. The profile, the dock's state, the firmware the
# owner accepted, what was found at boot.
MACHINE_DB = os.path.join(STATE_DIR, "hydroc.db")
# Each user's, under $XDG_STATE_HOME (~/.local/state): what the tray shows,
# the display's colour modes. Root never touches it.
USER_DIR = "hydroc"
USER_FILE = "user.db"
