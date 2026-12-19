# SPDX-License-Identifier: MIT
"""The Uniwill EC, through the firmware's own ACPI methods.

The DSDT wraps the EC's memory window in `\\_SB.INOU.ECRR` (read one byte)
and `\\_SB.INOU.ECRW` (write one), serialised behind the ACPI mutex UWOL.
Going through those is materially safer than poking /dev/mem, which bypasses
the lock and can race the EC's own firmware. The window's MMIO base differs
by model (0xFE410000 on the G1, 0xFED50000 on the G2); nothing here uses it.

Two layers:

    Transport   one byte at a time, by address: acpi_call, the 6 ms gap,
                the locks, and an allow-list of addresses it may write.
                Read-only unless it is given one. Diagnostic scripts use
                this directly, with their own allow-lists.
    EC          a variant's registers by name, from its YAML. Writes only
                what the YAML marks `access: rw`, and confirms each by
                reading it back. Classes in vendors/brands/ use this, and
                never an address.

ECRW reports success for writes that do nothing (anything aimed at the
0x04xx live window, for one), so a write is only done once it reads back.
"""

from __future__ import annotations

import fcntl
import os
import threading
import time
from typing import Mapping

CALL = "/proc/acpi/call"
ECRR = r"\_SB.INOU.ECRR"
ECRW = r"\_SB.INOU.ECRW"

# Minimum gap between EC accesses. uniwill-acpi.c uses UNIWILL_EC_DELAY_US =
# 6000 and sleeps usleep_range(6000, 12000) after every ECRR/ECRW, because the
# OEM software does. Going faster stopped the G1's fans -- see Transport._call.
EC_DELAY_S = 0.006

# Cross-process half of Transport._lock. The daemon and a probe run side by
# side, and /proc/acpi/call is one global request/response file: without
# this, each can read the other's answer.
LOCK_PATH = "/run/openchassis/ec.lock"


def parse_reply(raw: str) -> str:
    """One /proc/acpi/call reply, with the buffer residue removed.

    Truncate at the FIRST null. Do not strip trailing ones.

    /proc/acpi/call hands back a fixed-size buffer, so a short reply leaves
    the tail of a longer previous one after the terminator. `rstrip("\\x00")`
    cannot see that -- the null is in the middle -- and the reply arrives as
    e.g. '0x3e\\x00alled', the remains of "not called".

    That is the real source of at least some of the "garbled replies" this
    project absorbed as EC flakiness. Truncating fails loudly rather than
    corrupting a value: a residue leaves the string unparseable instead of
    plausibly wrong.

    Public because nine probe scripts each hand-rolled this read and each got
    it wrong the same way. Importing one correct version is the only form of
    this fix that stays fixed.
    """
    return raw.split("\x00", 1)[0].strip()


class ECUnavailable(RuntimeError):
    """acpi_call is missing, or we are not root."""


class ECWriteRejected(RuntimeError):
    """The write was refused here, or accepted by ECRW and not taken."""


class Transport:
    """One EC byte at a time, by address, serialised and paced.

    /proc/acpi/call is a single global file: you write the expression, then
    read the result. Two threads doing that concurrently interleave and each
    reads the other's answer. The server handles requests on threads, so every
    access is serialised here -- the ACPI UWOL mutex protects the EC from the
    firmware's side, but nothing protects this file from ours.

    `writable` is the set of addresses write() may touch. The default is
    none: a transport nobody gave an allow-list to is read-only.
    """

    # Class-level, and always reached through Transport rather than `cls`:
    # there is one EC, so one lock, one pacing clock and one lock file,
    # whatever subclass or instance is talking to it.
    _lock = threading.RLock()
    _last_access = 0.0
    _lockfd: int | None = None

    def __init__(self, path: str = CALL, *, read_method: str = ECRR,
                 write_method: str = ECRW, gap_s: float = EC_DELAY_S,
                 writable: frozenset[int] = frozenset()):
        self.path = path
        self.read_method = read_method
        self.write_method = write_method
        self.gap_s = gap_s
        self.writable = frozenset(writable)

    @classmethod
    def from_chassis(cls, chassis: Mapping, writable: frozenset[int] = frozenset()):
        """A transport set up from config/chassis/uniwill.yaml."""
        ec = chassis["ec"]
        return cls(ec["acpi_call"], read_method=ec["read_method"],
                   write_method=ec["write_method"],
                   gap_s=ec["access_gap_ms"] / 1000, writable=writable)

    @staticmethod
    def _process_lock() -> int | None:
        """The cross-process lock's fd, opened once; None where it cannot be
        (not root -- and then the EC is unavailable anyway)."""
        if Transport._lockfd is None:
            try:
                os.makedirs(os.path.dirname(LOCK_PATH), mode=0o755, exist_ok=True)
                Transport._lockfd = os.open(LOCK_PATH, os.O_RDWR | os.O_CREAT
                                            | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
            except OSError:
                Transport._lockfd = -1
        return Transport._lockfd if Transport._lockfd >= 0 else None

    # -- availability -----------------------------------------------------

    @staticmethod
    def available(path: str = CALL) -> tuple[bool, str]:
        if os.geteuid() != 0:
            return False, "requires root"
        if not os.path.exists(path):
            return False, "acpi_call not loaded (modprobe acpi_call)"
        return True, ""

    def _call(self, expr: str) -> str:
        with Transport._lock:
            # Another process holding the lock has just used the EC, and its
            # access is not in our _last_access: give the EC its full settling
            # time after taking the lock from it.
            fd = Transport._process_lock()
            waited = False
            if fd is not None:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    fcntl.flock(fd, fcntl.LOCK_EX)
                    waited = True
            # The EC needs settling time between accesses. uniwill-acpi.c:
            #
            #   /* The OEM software always sleeps up to 6 ms after reading/
            #      writing EC registers, so we emulate this behaviour for
            #      maximum compatibility. */
            #   #define UNIWILL_EC_DELAY_US 6000
            #
            # and applies usleep_range() after every ECRR and ECRW. We did not,
            # and back-to-back reads STOPPED THE G1's FANS: the EC services our
            # ACPI calls on the same firmware loop that runs its fan control,
            # and hammering it starves that loop. Ten reads with no write at
            # all were enough (tools/diagnostics/hydroc16_g1/fan_recover.py).
            #
            # Not optional, and not a probe-only concern: the daemon reads a
            # dozen registers back to back, once per UI poll.
            elapsed = time.monotonic() - Transport._last_access
            if waited:
                time.sleep(self.gap_s)
            elif elapsed < self.gap_s:
                time.sleep(self.gap_s - elapsed)
            try:
                with open(self.path, "w") as fh:
                    fh.write(expr)
                with open(self.path) as fh:
                    return parse_reply(fh.read())
            except OSError as e:
                raise ECUnavailable(f"{self.path}: {e}") from e
            finally:
                Transport._last_access = time.monotonic()
                if fd is not None:
                    fcntl.flock(fd, fcntl.LOCK_UN)

    # -- primitives -------------------------------------------------------

    def read(self, addr: int) -> int:
        raw = self._call(f"{self.read_method} 0x{addr:X}")
        if raw.startswith("Error"):
            raise ECUnavailable(f"read 0x{addr:04X}: {raw}")
        try:
            return int(raw, 16) & 0xFF
        except ValueError as e:
            raise ECUnavailable(
                f"read 0x{addr:04X}: unparseable reply {raw!r}") from e

    def may_write(self, addr: int) -> bool:
        return addr in self.writable

    def refusal(self, addr: int) -> str:
        """Why `addr` is not written, for the exception."""
        return f"0x{addr:04X}: not written -- not on this transport's allow-list"

    def write(self, addr: int, value: int) -> None:
        # The backstop under every other check: an address nobody has
        # measured is never written, whatever path asks for it.
        if not self.may_write(addr):
            raise ECWriteRejected(self.refusal(addr))
        raw = self._call(f"{self.write_method} 0x{addr:X} 0x{value & 0xFF:X}")
        if raw.startswith("Error"):
            raise ECUnavailable(f"write 0x{addr:04X}: {raw}")

    def write_verify(self, addr: int, value: int, retries: int = 2,
                     mask: int = 0xFF) -> None:
        """Write, then confirm by reading back the bits of `mask` (all of
        them unless the EC is known to change some itself).

        Necessary because ECRW returns success for writes the EC ignores.
        """
        value &= 0xFF
        # max(1, ...) so there is always an attempt and `got` is always bound.
        with Transport._lock:
            for _attempt in range(max(1, retries + 1)):
                self.write(addr, value)
                time.sleep(0.05)
                got = self.read(addr)
                if got & mask == value & mask:
                    return
            raise ECWriteRejected(
                f"0x{addr:04X}: wrote 0x{value:02X}, reads back 0x{got:02X}")

    def update_bits(self, addr: int, mask: int, value: int) -> None:
        with Transport._lock:                 # read-modify-write is atomic
            cur = self.read(addr)
            self.write_verify(addr, (cur & ~mask) | (value & mask))


class EC:
    """A variant's EC registers, by the names its YAML gives them.

    `registers` is the variant's merged `registers:` map. Only registers
    marked `access: rw` can be written, and only those addresses are on the
    transport's allow-list, so the guard holds at both layers.
    """

    def __init__(self, chassis: Mapping, registers: Mapping,
                 transport: Transport | None = None):
        self.registers = dict(registers)
        writable = frozenset(a for r in self.registers.values()
                             if r["access"] == "rw" for a in _span(r))
        self.transport = transport or Transport.from_chassis(chassis, writable)
        if transport is not None:
            self.transport.writable = writable

    def _reg(self, name: str) -> Mapping:
        try:
            return self.registers[name]
        except KeyError:
            raise KeyError(f"no register {name!r} in this variant's data") from None

    def read(self, name: str) -> int | bytes:
        """A byte, a multi-byte value (`width`), or a table (`length`) as bytes."""
        reg = self._reg(name)
        addr = reg["addr"]
        with Transport._lock:
            if "length" in reg:
                return bytes(self.transport.read(addr + i) for i in range(reg["length"]))
            if "width" in reg:
                raw = bytes(self.transport.read(addr + i) for i in range(reg["width"]))
                return int.from_bytes(raw, reg["endian"])
            return self.transport.read(addr)

    def mask(self, name: str, *fields: str) -> int:
        """The bits of `fields` in register `name`, ORed together."""
        reg = self._reg(name)
        out = 0
        for f in fields:
            try:
                spec = reg.get("fields", {})[f]
            except KeyError:
                raise KeyError(f"register {name!r} has no field {f!r}") from None
            out |= ((1 << spec.get("width", 1)) - 1) << spec["bit"]
        return out

    def field(self, name: str, field: str) -> int:
        """One field's value, shifted down."""
        spec = self._reg(name).get("fields", {}).get(field)
        if spec is None:
            raise KeyError(f"register {name!r} has no field {field!r}")
        return (self.read(name) >> spec["bit"]) & ((1 << spec.get("width", 1)) - 1)

    def write(self, name: str, value: int, *, mask: int = 0xFF) -> None:
        """One byte, confirmed by reading back the bits of `mask`."""
        reg = self._reg(name)
        if reg["access"] != "rw":
            raise ECWriteRejected(f"{name}: not written -- the data marks it "
                                  f"read-only (access: {reg['access']})")
        if "length" in reg or "width" in reg:
            raise ECWriteRejected(f"{name}: not written -- a table takes "
                                  f"write_table(), and wider values aren't written")
        self.transport.write_verify(reg["addr"], value, mask=mask)

    def write_table(self, name: str, data: bytes) -> None:
        """A table (`length`), every byte confirmed by reading it back.
        Only bytes that differ are written; the length must be the table's."""
        reg = self._reg(name)
        if reg["access"] != "rw" or "length" not in reg:
            raise ECWriteRejected(f"{name}: not written -- not a writable table")
        if len(data) != reg["length"]:
            raise ECWriteRejected(f"{name}: {len(data)} bytes for a table of "
                                  f"{reg['length']}; nothing was written")
        with Transport._lock:
            for i, v in enumerate(data):
                if self.transport.read(reg["addr"] + i) != v:
                    self.transport.write_verify(reg["addr"] + i, v)

    def wait_for(self, name: str, mask: int, want: int, timeout_s: float,
                 poll_s: float = 0.1) -> int | None:
        """Poll until `name & mask == want`. Returns the last reading if it
        never got there, None if it did."""
        end = time.monotonic() + timeout_s
        while True:
            got = self.read(name)
            if got & mask == want & mask:
                return None
            if time.monotonic() >= end:
                return got
            time.sleep(poll_s)


def _span(reg: Mapping) -> range:
    return range(reg["addr"], reg["addr"] + reg.get("length", reg.get("width", 1)))
