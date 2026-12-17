# SPDX-License-Identifier: MIT
"""The LPP (Liquid Propulsion Package), Eluktronics's liquid-cooling dock.

It speaks Bluetooth LE and carries 8-byte frames over the Nordic UART
Service. What it advertises as, its characteristics and its pump codes are
config/'s (the family's `dock:`); the frames are here:

    FE 1B 01 <speed>  00 00 00 EF     fan speed, 0-100 decimal
    FE 1C 01 3C <mode> 00 00 EF       pump mode
    FE 1C 00 3C <mode> 00 00 EF       pump off (the 01 is "on"; mode: medium's, as measured)
    FE 1E 01 00 B8 FF 00 EF           init, purpose unknown
    FE 33 00 00 00 00 00 EF           status poll / keepalive

Protocol credit: the frame layout, service UUIDs and pump-mode encoding were
established by LibreLPP (https://github.com/Sebastian-Alexis/LibreLPP, MIT,
Copyright (c) 2024 sra). This module is an independent implementation
against those facts rather than a copy of that code, but the knowledge is
theirs and this project would not have had it otherwise.

Pure: it builds frames and touches no transport. The BLE link is the
engine's (hydroc.lpp.service).
"""

from __future__ import annotations

from typing import Mapping

from vendors.compat import override
from vendors.models import Cooling
from vendors.protocols import DockAdapter

FRAME_START = 0xFE
FRAME_END = 0xEF
FRAME_LEN = 8

CMD_FAN = 0x1B
CMD_PUMP = 0x1C
CMD_INIT_UNKNOWN = 0x1E
CMD_STATUS = 0x33

FAN_MIN, FAN_MAX = 0, 100
INIT_PUMP = "medium"                # the pump mode the init sequence sets
INIT_FAN = 60                       # and the fan, percent (LibreLPP's 0x3C)

# The trailing b"sw" is not a framed command and is sent verbatim, once.
INIT_TRAILER = b"sw"


def frame(cmd: int, *payload: int) -> bytes:
    """FE <cmd> <5 payload bytes> EF, zero-padded."""
    body = list(payload)[:5] + [0] * (5 - len(payload))
    return bytes([FRAME_START, cmd, *body, FRAME_END])


PUMP_ON, PUMP_OFF = 0x01, 0x00     # the pump frame's third byte
PUMP_ARG = 0x3C                     # its fourth: always this; others changed nothing


def problems(data: Mapping, where: str) -> list[str]:
    names = [m["name"] for m in data["pump_modes"]]
    codes = [m["code"] for m in data["pump_modes"] if "code" in m]
    out = []
    if len(set(names)) != len(names) or len(set(codes)) != len(codes):
        out.append(f"{where}: pump_modes repeats a name or a code")
    stops = [i for i, m in enumerate(data["pump_modes"]) if m.get("stops")]
    if len(stops) > 1 or stops and stops != [0]:
        out.append(f"{where}: only the first (lowest) pump mode may stop the pump")
    if INIT_PUMP not in names:
        out.append(f"{where}: pump_modes has no {INIT_PUMP!r}, which the init sequence sets")
    return out


class Lpp(DockAdapter):

    def __init__(self, data: Mapping):
        ble = data["ble"]
        self.name = ble["name"]
        c = data["cooling"]
        self.cooling = Cooling(c["id"], c["label"], c.get("icon", ""))
        self.tx_uuid = ble["tx"]
        self.rx_uuid = ble["rx"]
        self.fan_range = (FAN_MIN, FAN_MAX)
        # The codes are NOT in speed order -- 0 is High, not Low -- and the
        # dock accepts any byte, so a code read as a scale puts it in the
        # wrong mode with no error. Names only, in config/'s order.
        self._codes = {m["name"]: m["code"] for m in data["pump_modes"] if "code" in m}
        self._names = {c: n for n, c in self._codes.items()}
        self.pump_modes = tuple(m["name"] for m in data["pump_modes"])
        self.pump_volts = {m["name"]: float(m["volts"]) for m in data["pump_modes"]
                           if m.get("volts") is not None}
        self.default_fan, self.default_pump = INIT_FAN, INIT_PUMP     # what init sets
        self.pump_off = next((m["name"] for m in data["pump_modes"] if m.get("stops")), None)

    @override
    def fan_frame(self, speed: int) -> bytes:
        speed = int(speed)
        if not FAN_MIN <= speed <= FAN_MAX:
            raise ValueError(f"fan speed {speed} out of range ({FAN_MIN}-{FAN_MAX})")
        return frame(CMD_FAN, 0x01, speed)

    @override
    def pump_frame(self, mode: str) -> bytes:
        if mode not in self.pump_modes:
            raise ValueError(f"unknown pump mode {mode!r} "
                             f"(want one of {', '.join(self.pump_modes)})")
        if mode == self.pump_off:
            # Stopped: "off" with the mode byte as measured, medium's.
            return frame(CMD_PUMP, PUMP_OFF, PUMP_ARG, self._codes[INIT_PUMP])
        return frame(CMD_PUMP, PUMP_ON, PUMP_ARG, self._codes[mode])

    @override
    def status_frame(self) -> bytes:
        return frame(CMD_STATUS)

    @override
    def init_frames(self) -> tuple[bytes, ...]:
        """The dock needs these before it takes anything else, and twice:
        the first pass is unreliable on a cold connection."""
        return (self.pump_frame(INIT_PUMP),
                frame(CMD_FAN, 0x01, INIT_FAN),
                frame(CMD_INIT_UNKNOWN, 0x01, 0x00, 0xB8, 0xFF),
                self.status_frame())

    @override
    def init_trailer(self) -> bytes:
        return INIT_TRAILER

    @override
    def pump_mode_of(self, code: int) -> str | None:
        return self._names.get(code)

    @override
    def describe(self, f: bytes) -> str:
        if len(f) != FRAME_LEN or f[0] != FRAME_START:
            return f.hex(" ")
        if f[1] == CMD_FAN:
            return f"fan {f[3]}%"
        if f[1] == CMD_PUMP:
            if f[2] == PUMP_OFF:
                return "pump off"
            return f"pump {self._names.get(f[4], f[4])}"
        if f[1] == CMD_STATUS:
            return "status"
        return f.hex(" ")
