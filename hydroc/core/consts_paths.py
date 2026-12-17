# SPDX-License-Identifier: MIT
"""Where the root service keeps what it must remember across boots."""

import os

STATE_DIR = "/var/lib/hydroc"
FOUND_PATH = os.path.join(STATE_DIR, "found-at-boot.json")
# The firmware versions the owner chose to run on anyway (hydroc.core.gate).
ACCEPTED_FIRMWARE_PATH = os.path.join(STATE_DIR, "accepted-firmware.json")
