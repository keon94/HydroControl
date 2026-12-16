# SPDX-License-Identifier: MIT
"""The ITE 8233 light bar, over hidraw: 8-byte control feature reports.

Which USB id the bar has is config/'s (`peripherals.lightbar.usb`); this is
the protocol. Verified on hardware (PID 0x7001); it matches tuxedo-drivers
ite_8291_lb.c and OpenRGB MR 3166, which both cover 0x7001:

    [0x14, 0x00, 0x01, R, G, B, 0, 0]           set palette slot 1
    [0x08, 0x22, 0x01, 0x01, bri, 0x01, 0, 0]   static, brightness 0-100
    off: 12 00 03 .. -> 08 05 .. -> 08 01 .. -> 1A ..

Setting colour or brightness turns the bar on; no commit needed. Byte 7 of
an 08h/14h/1Ah packet is `save`, and save=1 writes the device's flash:
nothing here sets it (tests/machines/test_no_flash_writes.py).

Effect packets, from tuxedo-drivers ite_8291_lb.c:

    [0x08, variant, mode, speed, brightness, colour_source, direction, 0x00]

    variant        by product: 0x22 for 0x7001 (0x02 = 0x6010, 0x21 = 0x7000)
    mode           0x01 mono   0x02 breathe  0x03 wave
                   0x04 clash  0x05 catchup  0x11 flash
    speed          0x01 fastest .. 0x0a slowest; mono passes 0x01
    colour_source  0x01 = palette slot 1, 0x08 = the 8-entry colour list
    direction      flash only: 0x00 none, 0x01 right, 0x02 left

Only mono is implemented upstream for 0x7001 -- every other effect hits
`default: return -ENOSYS` there. The mode codes came from the 0x7000/0x6010
tables; MODES is what a probe actually observed on the bar.
"""

from __future__ import annotations

import array
import fcntl
import glob
import os

from vendors.compat import override
from vendors.components.models import LightbarMode
from vendors.models import UsbId
from vendors.protocols import LightbarAdapter

HIDIOCSFEATURE_9 = 0xC0094806       # _IOC(_IOC_WRITE|_IOC_READ, 'H', 0x06, 9)
HIDRAW = "/sys/class/hidraw"

# The effect packet's second byte, by product. Only 0x7001 has been run.
VARIANT_BYTE = {0x7001: 0x22}

SOURCE_PALETTE = 0x01               # single colour, from slot 1
SOURCE_LIST = 0x08                  # the 8-entry colour list
LIST_LENGTH = 8

# The colour source is not cosmetic: breathing renders as a solid unchanging
# colour under 0x01 and only animates under 0x08, so it is driven from the
# colour list with every slot set to the same colour -- that breathes in one
# chosen colour instead of cycling eight. Wave and catchup run their own
# colours and ignore whatever is written.
#
# Flash (0x11) is absent deliberately: it was probed at sources 0x01 and 0x08
# and directions 0x00/0x01/0x02, and turns the bar off every time. It exists
# upstream only for PID 0x6010.
MODES = {
    "static":    LightbarMode(0x01, SOURCE_PALETTE, "slot"),
    "breathing": LightbarMode(0x02, SOURCE_LIST,    "list"),
    "wave":      LightbarMode(0x03, SOURCE_PALETTE, None),
    "clash":     LightbarMode(0x04, SOURCE_PALETTE, "slot"),
    "catchup":   LightbarMode(0x05, SOURCE_PALETTE, None),
}


def _clamp(v, lo: int, hi: int) -> int:
    return max(lo, min(hi, int(v)))


class Lightbar(LightbarAdapter):
    """One ITE 8233, found by its USB id among the hidraw nodes."""

    def __init__(self, usb: UsbId, hidraw: str = HIDRAW, dev: str = "/dev"):
        self.usb = usb
        self.variant = VARIANT_BYTE[usb.product]
        # HID_ID=0003:0000048D:00007001 in the hidraw node's uevent. The
        # hidraw index is NOT stable: it moves with USB enumeration order.
        self._hid_id = f"{usb.vendor:08X}:{usb.product:08X}"
        self._hidraw, self._dev = hidraw, dev
        self._node: str | None = None

    @override
    def __str__(self) -> str:
        return f"ITE 8233 ({self.usb})"

    def find(self, refresh: bool = False) -> str | None:
        """The bar's hidraw node, cached; None if it isn't there."""
        if self._node is not None and not refresh:
            return self._node
        self._node = None
        for path in sorted(glob.glob(os.path.join(self._hidraw, "hidraw*"))):
            try:
                with open(os.path.join(path, "device", "uevent")) as fh:
                    blob = fh.read().upper()
            except OSError:
                continue
            if self._hid_id in blob:
                self._node = os.path.join(self._dev, os.path.basename(path))
                break
        return self._node

    @override
    def present(self) -> bool:
        return self.find() is not None

    @override
    def modes(self) -> tuple[str, ...]:
        return tuple(MODES)

    def send(self, pkt8: bytes) -> str:
        """One 8-byte control feature report. "" on success, else why."""
        report = bytes([0x00]) + bytes(pkt8[:8]).ljust(8, b"\x00")
        # Retry once against a freshly found node: the device may have been
        # re-enumerated (suspend/resume, hub reset) since it was cached.
        for attempt in (0, 1):
            node = self.find(refresh=bool(attempt))
            if node is None:
                continue
            try:
                fd = os.open(node, os.O_RDWR)
                try:
                    fcntl.ioctl(fd, HIDIOCSFEATURE_9, array.array("B", report), True)
                finally:
                    os.close(fd)
                return ""
            except OSError as e:
                if attempt:
                    return f"{node}: {e}"
        return f"{self} not found"

    def palette(self, index: int, rgb: tuple[int, int, int]) -> str:
        """Write one colour-list slot (1-8). Slot 1 is what mono uses."""
        r, g, b = (c & 0xFF for c in rgb)
        return self.send(bytes([0x14, 0x00, index & 0xFF, r, g, b, 0x00, 0x00]))

    def colour_list(self, colours) -> str:
        """Write all eight colour-list slots."""
        for i, c in enumerate(list(colours)[:LIST_LENGTH], start=1):
            err = self.palette(i, c)
            if err:
                return err
        return ""

    @override
    def effect(self, mode: str, speed: int = 5, brightness: int = 100,
               rgb: tuple[int, int, int] | None = None, direction: int = 0,
               source: int | None = None) -> str:
        """`source` overrides the mode's colour source, for probing only.

        The colour goes before the effect packet: sent alone, the effect
        keeps whatever colour the bar already had."""
        entry = MODES.get(mode)
        if entry is None:
            return f"unknown light bar mode {mode!r}"
        b = _clamp(brightness, 0, self.max_brightness)
        if b <= 0:
            return self.off()
        if rgb is not None and entry.colour_from == "slot":
            err = self.palette(1, rgb)
        elif rgb is not None and entry.colour_from == "list":
            err = self.colour_list([rgb] * LIST_LENGTH)
        else:
            err = ""
        if err:
            return err
        src = entry.source if source is None else source
        spd = 0x01 if entry.code == 0x01 else _clamp(speed, 1, 10)
        return self.send(bytes([0x08, self.variant, entry.code, spd, b,
                                src & 0xFF, direction & 0xFF, 0x00]))

    @override
    def off(self) -> str:
        for pkt in (
            bytes([0x12, 0x00, 0x03, 0x00, 0x00, 0x00, 0x00, 0x00]),
            bytes([0x08, 0x05, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]),
            bytes([0x08, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]),
            bytes([0x1A, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]),
        ):
            err = self.send(pkt)
            if err:
                return err
        return ""
