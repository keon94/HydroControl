# SPDX-License-Identifier: MIT
"""UEFI variables, through efivarfs.

Each file under /sys/firmware/efi/efivars is named `<Name>-<vendor GUID>`
and holds 4 bytes of attributes, little-endian, then the data.

These are non-volatile: unlike the EC's settings, a power cycle does not
undo a write. So this never creates a variable (fabricating one is how a
board gets bricked), only rewrites one that exists, attributes unchanged
unless the caller passes others.
"""

from __future__ import annotations

import os
import subprocess

from vendors.generic.models import Variable

EFIVARS = "/sys/firmware/efi/efivars"


class UefiError(RuntimeError):
    """A variable that can't be read or written as asked."""


def full_name(name: str, guid: str) -> str:
    return f"{name}-{guid}"


class Variables:
    """The variables under one efivarfs mount."""

    def __init__(self, root: str = EFIVARS):
        self.root = root

    def available(self) -> bool:
        return os.path.isdir(self.root)

    def path(self, name: str) -> str:
        return os.path.join(self.root, name)

    def exists(self, name: str) -> bool:
        return os.path.exists(self.path(name))

    def read(self, name: str) -> Variable:
        try:
            with open(self.path(name), "rb") as fh:
                raw = fh.read()
        except OSError as e:
            raise UefiError(f"{name}: {e.strerror or e}") from e
        if len(raw) < 5:
            raise UefiError(f"{name}: only {len(raw)} bytes")
        return Variable(int.from_bytes(raw[:4], "little"), raw[4:])

    def write(self, name: str, attrs: int, data: bytes) -> None:
        """Rewrite an existing variable.

        Attributes and data must reach the kernel in ONE write -- efivarfs
        rejects a partial one -- and the immutable flag has to come off
        first. O_CREAT is never passed, so a missing variable stays missing.
        """
        path = self.path(name)
        if not os.path.exists(path):
            raise UefiError(f"{name}: does not exist, and is never created")
        subprocess.run(["chattr", "-i", path], capture_output=True)
        buf = attrs.to_bytes(4, "little") + data
        try:
            fd = os.open(path, os.O_WRONLY)
        except OSError as e:
            raise UefiError(f"{name}: {e.strerror or e}") from e
        try:
            n = os.write(fd, buf)
        except OSError as e:
            raise UefiError(f"{name}: {e.strerror or e}") from e
        finally:
            os.close(fd)
        if n != len(buf):
            raise UefiError(f"{name}: short write ({n}/{len(buf)})")
