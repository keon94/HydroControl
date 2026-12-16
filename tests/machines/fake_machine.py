# SPDX-License-Identifier: MIT
"""A HYDROC-16 G2 as the operating system sees it, for tests.

Fakes only what sits outside this repository and will not move when the code
does: the /proc/acpi/call file, efivarfs, the DMI files, the uniwill-laptop
driver's sysfs, root, and `chattr`.
Everything above that runs for real, so a test driving the engine through
this exercises identification, the EC transport, the write guard and the
firmware-variable code -- wherever in the tree they live.

Intercepted by path, so it works whichever module opens the file:

    /proc/acpi/call          ECRR / ECRW expressions against `regs`
    /sys/class/dmi/id/*      `dmi`; a field not listed does not exist
    /sys/firmware/efi/*      a temporary directory holding `efivars`
    the driver's sysfs       a temporary directory: the INOU0000:00 platform
                             device, BAT0 and /sys/class/hwmon. Unbound and
                             empty unless `driver=True`, which gives what the
                             G2's driver showed (2026-12-16): three toggles,
                             charge_types, and the hwmon temps and fans

Every EC write lands in `ec_writes` as (address, value), and the name of every
firmware variable opened for writing in `uefi_writes`, in order.

The firmware model is the measured one (2026-12-15, EC 1.50, BIOS
N.1.39ELU10): writing 0x0751 makes the firmware update its mode record at
0x07E8, unless `follows` is False.
"""

from __future__ import annotations

import builtins
import io
import glob
import os
import re
import subprocess
import tempfile
from unittest import mock

from vendors.compat import override

ACPI_CALL = "/proc/acpi/call"
DMI = "/sys/class/dmi/id"
EFIVARS = "/sys/firmware/efi/efivars"
SYSFS = ("/sys/bus/platform/devices/INOU0000:00", "/sys/class/power_supply/BAT0",
         "/sys/class/hwmon")

# What the G2's uniwill-laptop exposes, measured 2026-12-16 with the
# HYDROC-16 G2 machine file: path under the fake sysfs -> contents.
G2_DRIVER = {
    "INOU0000:00/fn_lock": "0",
    "INOU0000:00/super_key_enable": "1",
    "INOU0000:00/ac_auto_boot": "0",
    "BAT0/charge_types": "Trickle [Standard] Long_Life",
    "hwmon/hwmon7/name": "uniwill",
    "hwmon/hwmon7/temp1_input": "56000", "hwmon/hwmon7/temp1_label": "CPU",
    "hwmon/hwmon7/temp2_input": "44000", "hwmon/hwmon7/temp2_label": "GPU",
    "hwmon/hwmon7/fan1_input": "1974", "hwmon/hwmon7/fan1_label": "Main",
    "hwmon/hwmon7/fan2_input": "2013", "hwmon/hwmon7/fan2_label": "Secondary",
    "hwmon/hwmon2/name": "nvme",
}
OEM_GUID = "9f33f85c-13ca-4fd1-9c4a-96217722c593"

G2_DMI = {
    "sys_vendor": "Eluktronics Inc.",
    "board_name": "HYDROC-16",
    "product_name": "HYDROC-16 G2",
    "product_sku": "HYDROC-16 G2",
    "bios_vendor": "American Megatrends International, LLC.",
    "bios_version": "N.1.39ELU10",
    "bios_release": "1.10",
    "ec_firmware_release": "1.50",
}

# 0x0751 -> what the firmware writes to 0x07E8 (measured: 0x18 Beast,
# 0x08 Balanced, 0x88 Office).
MODE_RECORD = {0x10: 0x18, 0x30: 0x18, 0x00: 0x08, 0x20: 0x08, 0xA0: 0x88}

_ECRR = re.compile(r"ECRR\s+0x([0-9A-Fa-f]+)\s*$")
_ECRW = re.compile(r"ECRW\s+0x([0-9A-Fa-f]+)\s+0x([0-9A-Fa-f]+)\s*$")


class _CallFile:
    """/proc/acpi/call: write an expression, read back the reply."""

    def __init__(self, machine: "FakeMachine"):
        self.m = machine

    def write(self, expr: str) -> int:
        self.m._reply = self.m._evaluate(expr)
        return len(expr)

    def read(self, *_a) -> str:
        return self.m._reply

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def close(self):
        pass


class _ChargeTypes(io.StringIO):
    """BAT0/charge_types: a write selects one of the listed tokens, which
    then reads back in brackets; any other token is EINVAL, as the driver."""

    def __init__(self, path: str):
        super().__init__()
        self.path = path

    @override
    def close(self):
        if not self.closed:
            want = self.getvalue().strip()
            with open(self.path) as fh:
                tokens = [t.strip("[]") for t in fh.read().split()]
            if want not in tokens:
                super().close()
                raise OSError(22, "Invalid argument", self.path)
            with open(self.path, "w") as fh:
                fh.write(" ".join(f"[{t}]" if t == want else t for t in tokens) + "\n")
        super().close()

    def __exit__(self, *exc):
        self.close()


class FakeMachine:
    """Install with `start()`; `stop()` (or addCleanup) removes it."""

    def __init__(self, regs: dict[int, int] | None = None,
                 dmi: dict[str, str] | None = None,
                 gpu_mode: int = 0x00, follows: bool = True, driver: bool = False):
        self.regs = {0x0740: 0x1A,          # project ID: G2
                     0x0741: 0x01,          # manual control, set by the driver
                     0x0751: 0x30,          # Beast
                     0x07E8: 0x18}
        self.regs.update(regs or {})
        self.dmi = dict(G2_DMI if dmi is None else dmi)
        self.follows = follows
        self.ec_writes: list[tuple[int, int]] = []
        self.uefi_writes: list[str] = []
        self._reply = ""
        self._tmp = tempfile.TemporaryDirectory()
        self.efivars = self._tmp.name
        self._patches = []
        self._sys_tmp = tempfile.TemporaryDirectory()
        self.sysfs = self._sys_tmp.name
        for d in SYSFS:
            os.makedirs(os.path.join(self.sysfs, os.path.basename(d)))
        if driver:
            self.bind_driver()
        # The G2's firmware variables: the mode byte at 0x62 of 180, and the
        # door that has to be written 0x01 first.
        self.put_var(f"OemMagicVariable-{OEM_GUID}", self.oem_data(gpu_mode))
        self.put_var(f"OemMagicDoor-{OEM_GUID}", b"\x00")

    # -- the driver's sysfs -------------------------------------------------

    def bind_driver(self, files: dict[str, str] | None = None) -> None:
        """Bind uniwill-laptop: the `driver` link, and its attributes."""
        for rel, text in (G2_DRIVER if files is None else files).items():
            path = os.path.join(self.sysfs, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as fh:
                fh.write(text + "\n")
        os.symlink("/dev/null", os.path.join(self.sysfs, "INOU0000:00", "driver"))

    def sys_path(self, rel: str) -> str:
        """A file under the fake driver sysfs: "BAT0/charge_types"."""
        return os.path.join(self.sysfs, rel)

    # -- firmware variables -------------------------------------------------

    @staticmethod
    def oem_data(mode_byte: int) -> bytes:
        data = bytearray(range(180))        # recognisable, so any other change shows
        data[0x62] = mode_byte
        return bytes(data)

    def put_var(self, name: str, data: bytes, attrs: int = 0x7) -> None:
        with builtins.open(os.path.join(self.efivars, name), "wb") as fh:
            fh.write(attrs.to_bytes(4, "little") + data)

    def var(self, name: str) -> tuple[int, bytes]:
        with builtins.open(os.path.join(self.efivars, name), "rb") as fh:
            raw = fh.read()
        return int.from_bytes(raw[:4], "little"), raw[4:]

    # -- the EC -------------------------------------------------------------

    def _evaluate(self, expr: str) -> str:
        if m := _ECRR.search(expr):
            return f"0x{self.regs.get(int(m.group(1), 16), 0):x}"
        if m := _ECRW.search(expr):
            addr, value = int(m.group(1), 16), int(m.group(2), 16) & 0xFF
            self.ec_writes.append((addr, value))
            self.regs[addr] = value
            if addr == 0x0751 and self.follows and value in MODE_RECORD:
                self.regs[0x07E8] = MODE_RECORD[value]
            return "0x0"
        return "Error: AE_NOT_FOUND"

    # -- path interception ----------------------------------------------------

    def _efi(self, path) -> str | None:
        """Where a faked path really is: efivarfs or the driver's sysfs."""
        p = os.fspath(path) if isinstance(path, (str, os.PathLike)) else None
        if p is None:
            return None
        if p == EFIVARS or p.startswith(EFIVARS + "/"):
            return self.efivars + p[len(EFIVARS):]
        for d in SYSFS:
            if p == d or p.startswith(d + "/"):
                return os.path.join(self.sysfs, os.path.basename(d)) + p[len(d):]
        return None

    def _open(self, real):
        def fake(file, mode="r", *args, **kw):
            p = os.fspath(file) if isinstance(file, (str, os.PathLike)) else None
            if p == ACPI_CALL:
                return _CallFile(self)
            if p is not None and p.startswith(DMI + "/"):
                field = p[len(DMI) + 1:]
                if field not in self.dmi:
                    raise FileNotFoundError(2, "No such file or directory", p)
                return __import__("io").StringIO(self.dmi[field] + "\n")
            if (e := self._efi(p)) is not None:
                if p.endswith("/BAT0/charge_types") and "w" in mode:
                    return _ChargeTypes(e)
                if p.startswith(EFIVARS) and any(c in mode for c in "wa+"):
                    self.uefi_writes.append(os.path.basename(p).split("-")[0])
                return real(e, mode, *args, **kw)
            return real(file, mode, *args, **kw)
        return fake

    def _os_open(self, real):
        def fake(path, flags, *args, **kw):
            if (e := self._efi(path)) is not None:
                if os.fspath(path).startswith(EFIVARS) and flags & (os.O_WRONLY | os.O_RDWR):
                    self.uefi_writes.append(
                        os.path.basename(os.fspath(path)).split("-")[0])
                return real(e, flags, *args, **kw)
            return real(path, flags, *args, **kw)
        return fake

    def _exists(self, real):
        def fake(path):
            p = os.fspath(path) if isinstance(path, (str, os.PathLike)) else None
            if p == ACPI_CALL:
                return True
            if p is not None and p.startswith(DMI + "/"):
                return p[len(DMI) + 1:] in self.dmi
            if (e := self._efi(p)) is not None:
                return real(e)
            return real(path)
        return fake

    def _isdir(self, real):
        def fake(path):
            if (e := self._efi(path)) is not None:
                return real(e)
            return real(path)
        return fake

    def _redirect(self, real):
        """A one-path os function (islink, scandir, listdir), redirected."""
        def fake(path=".", *args, **kw):
            if (e := self._efi(path)) is not None:
                return real(e, *args, **kw)
            return real(path, *args, **kw)
        return fake

    def _glob(self, real):
        def fake(pattern, *args, **kw):
            for d in SYSFS:
                if pattern.startswith(d + "/"):
                    root = self._efi(d)
                    return [d + m[len(root):]
                            for m in real(root + pattern[len(d):], *args, **kw)]
            return real(pattern, *args, **kw)
        return fake

    def _run(self, real):
        def fake(cmd, *args, **kw):
            if isinstance(cmd, (list, tuple)) and cmd and cmd[0] == "chattr":
                return subprocess.CompletedProcess(cmd, 0, b"", b"")
            return real(cmd, *args, **kw)
        return fake

    def start(self) -> "FakeMachine":
        for target, attr, make in (
                (builtins, "open", self._open),
                (os, "open", self._os_open),
                (os.path, "exists", self._exists),
                (os.path, "isdir", self._isdir),
                (os.path, "islink", self._redirect),
                (os.path, "isfile", self._redirect),
                (os, "listdir", self._redirect),
                (glob, "glob", self._glob),
                (subprocess, "run", self._run)):
            p = mock.patch.object(target, attr, make(getattr(target, attr)))
            p.start()
            self._patches.append(p)
        p = mock.patch.object(os, "geteuid", return_value=0)
        p.start()
        self._patches.append(p)
        return self

    def stop(self) -> None:
        while self._patches:
            self._patches.pop().stop()
        self._tmp.cleanup()
        self._sys_tmp.cleanup()
