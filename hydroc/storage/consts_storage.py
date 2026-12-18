# SPDX-License-Identifier: MIT
"""Where the app keeps what it must remember across boots."""

import os

STATE_DIR = "/var/lib/hydroc"
# The machine's store (hydroc.storage.store): written by the service as
# root, readable by all. The profile, the dock's state, the firmware the
# owner accepted, what was found at boot.
MACHINE_DB = os.path.join(STATE_DIR, "hydroc.db")
# Each user's, under $XDG_STATE_HOME (~/.local/state): what the tray shows,
# the display's colour modes. Root never touches it.
USER_DIR = "hydroc"
USER_FILE = "user.db"

# Before the store, each was a JSON file: taken in once (Section.adopt),
# then kept beside, renamed .bak.
LEGACY_PROFILE = "/etc/hydroc/profile.json"
LEGACY_DOCK = "/etc/hydroc/lpp.json"
LEGACY_FOUND = os.path.join(STATE_DIR, "found-at-boot.json")
LEGACY_ACCEPTED_FIRMWARE = os.path.join(STATE_DIR, "accepted-firmware.json")
LEGACY_TRAY = os.path.join("hydroc", "tray.json")          # under $XDG_CONFIG_HOME
LEGACY_DISPLAY = os.path.join("hydroc", "display.json")    # under $XDG_CONFIG_HOME
