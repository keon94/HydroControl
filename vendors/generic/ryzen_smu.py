# SPDX-License-Identifier: MIT
"""The AMD SMU's mailboxes, through the ryzen_smu kernel module's sysfs.

An AMD CPU's power limits are held by its System Management Unit, which
takes commands through mailboxes. ryzen_smu (a GPL kernel module, packaged
as DKMS; nothing of it is copied here) exposes them as files under
/sys/kernel/ryzen_smu_drv:

    smu_args       six little-endian u32 arguments, written all at once;
                   after a command they read back as its six results
    mp1_smu_cmd    a u32 command for the MP1 mailbox: writing it sends
                   it with the arguments; reading it back is the response
    rsmu_cmd       the same, for the RSMU mailbox
    codename       the CPU family as the module numbers it, decimal

Which command numbers mean what differs between CPU families, so they're the
machine's data (config/), never this module's. Every file is root-only to
write.
"""

from __future__ import annotations

import os
import struct
import threading

ROOT = "/sys/kernel/ryzen_smu_drv"
MAILBOXES = {"mp1": "mp1_smu_cmd", "rsmu": "rsmu_cmd"}
ARGS = 6

# The SMU's response codes, as ryzen_smu reports them.
OK = 0x01
RESPONSES = {0x01: "ok", 0xFF: "failed", 0xFE: "unknown command",
             0xFD: "rejected: a prerequisite isn't met", 0xFC: "busy",
             0xFB: "timed out", 0xFA: "invalid argument", 0xF9: "unsupported"}
UNKNOWN_COMMAND = 0xFE


class SmuError(RuntimeError):
    """The SMU refused a command or couldn't be reached. Says whether
    anything was sent."""


class Smu:
    """One SMU. A command is the arguments write, the command write, and the
    response read: three file operations that another command between them
    would garble, so they're serialised within this process."""

    _lock = threading.Lock()

    def __init__(self, root: str = ROOT):
        self.root = root

    def available(self) -> tuple[bool, str]:
        """Whether commands can be sent, and if not why, for people."""
        if not os.path.isdir(self.root):
            return False, "the ryzen_smu module isn't loaded"
        missing = [f for f in ("smu_args", *MAILBOXES.values())
                   if not os.path.exists(os.path.join(self.root, f))]
        if missing:
            return False, f"ryzen_smu has no {', '.join(missing)} here"
        return True, ""

    def codename(self) -> int | None:
        try:
            with open(os.path.join(self.root, "codename")) as fh:
                return int(fh.read().strip())
        except (OSError, ValueError):
            return None

    def _write(self, name: str, data: bytes) -> None:
        fd = os.open(os.path.join(self.root, name), os.O_WRONLY)
        try:
            if os.write(fd, data) != len(data):
                raise OSError(f"short write to {name}")
        finally:
            os.close(fd)

    def _read(self, name: str, size: int) -> bytes:
        with open(os.path.join(self.root, name), "rb") as fh:
            return fh.read(size)

    def send(self, mailbox: str, op: int, *args: int) -> int:
        """Send `op` with `args` (at most six u32) to `mailbox` ("mp1" or
        "rsmu"). The response code; SmuError when it couldn't be sent."""
        if mailbox not in MAILBOXES:
            raise ValueError(f"no mailbox {mailbox!r}")
        if len(args) > ARGS or any(not 0 <= a < 1 << 32 for a in args):
            raise ValueError(f"at most {ARGS} arguments, each a u32")
        if not 0 <= op <= 0xFF:
            raise ValueError(f"command 0x{op:X} is wider than a byte")
        padded = (*args, *(0,) * (ARGS - len(args)))
        cmd = MAILBOXES[mailbox]
        with self._lock:
            try:
                self._write("smu_args", struct.pack(f"<{ARGS}I", *padded))
                self._write(cmd, struct.pack("<I", op))
                raw = self._read(cmd, 4)
            except OSError as e:
                raise SmuError(f"{mailbox} 0x{op:02X}: {e}") from e
        if len(raw) != 4:
            raise SmuError(f"{mailbox} 0x{op:02X}: the response was {len(raw)} bytes")
        return struct.unpack("<I", raw)[0]

    def command(self, choices, *args: int) -> str:
        """Send the first of `choices` ((mailbox, op) pairs) the SMU knows:
        one answering "unknown command" moves on to the next, anything else
        but OK raises. The mailbox that took it."""
        tried = []
        for mailbox, op in choices:
            r = self.send(mailbox, op, *args)
            if r == OK:
                return mailbox
            tried.append(f"{mailbox} 0x{op:02X}: {RESPONSES.get(r, f'0x{r:02X}')}")
            if r != UNKNOWN_COMMAND:
                break
        raise SmuError("the SMU refused it (" + "; ".join(tried) + ")")
