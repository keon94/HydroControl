# SPDX-License-Identifier: MIT
"""The LPP (Liquid Propulsion Package), Eluktronics's liquid-cooling dock.

It speaks Bluetooth LE and carries 8-byte frames over the Nordic UART
Service. What it advertises as, its characteristics and its pump codes are
config/'s (the family's `dock:`); the frames are here:

    FE 1B 01 <speed>  00 00 00 EF     fan speed, 0-100 decimal
    FE 1C 01 3C <mode> 00 00 EF       pump mode
    FE 1C 00 3C <mode> 00 00 EF       pump off (the 01 is "on"; mode: medium's, as measured)
    FE 1E 01 <R> <G> <B> <effect> EF  the light: an effect in a colour (init: config/'s default)
    FE 1E 00 00 00 00 00 EF           the light off
    FE 33 01 <R> <G> <B> <effect> EF  the light's second layer: an effect over the first
    FE 33 00 00 00 00 00 EF           the second layer off (LibreLPP's "status poll")
    FE 32 00 00 00 00 00 EF           ask the flow meter (the keepalive)
    FE 19 01 04 50 00 00 EF           fill (priming) mode on
    FE 19 00 04 00 00 00 EF           fill mode off

It sends, among ASCII lines (its firmware version):

    FE 31 05 <state> EF               the flow meter: state 02 is coolant
                                      flowing, anything else is not

The fill routine is the maker's: fill mode on, the fan at 50 %, then eight
cycles of pump stopped 0.5 s, pump at 8 V and 100 % duty 5.5 s, stopped
2.5 s (about 68 s), then fill mode off. Pulsing the pump pushes the air out
of the loop; run it after filling the reservoir or reconnecting the hoses.

Protocol credit: the frame layout, service UUIDs and pump-mode encoding were
established by LibreLPP (https://github.com/Sebastian-Alexis/LibreLPP, MIT,
Copyright (c) 2024 sra). This module is an independent implementation
against those facts rather than a copy of that code, but the knowledge is
theirs and this project would not have had it otherwise. The fill routine,
the 0x19 system command, the flow meter (0x31, 0x32), the pump frame's duty
and voltage bytes, the light's effects and off, and its second layer (0x33,
which overrides the first on this dock, the LCT22002) are documented by
watercooler-manager (https://github.com/tomups/watercooler-manager) and
Uniwill Control Utility, both GPL-3.0: only those facts are used here, none of
their code. LibreLPP's keepalive was FE 33 00 ...: on this dock that turns the
second layer off, so the keepalive asks the flow meter instead.

Pure: it builds frames and touches no transport. The BLE link is the
engine's (hydroc.lpp.service).
"""

from __future__ import annotations

from typing import Mapping

from vendors.compat import override
from vendors.models import Cooling, DockLight, DockLightEffect, DockStep
from vendors.protocols import DockAdapter

FRAME_START = 0xFE
FRAME_END = 0xEF
FRAME_LEN = 8

CMD_FAN = 0x1B
CMD_PUMP = 0x1C
CMD_LIGHT = 0x1E
CMD_LIGHT_LAYER = 0x33             # the light's second layer
CMD_SYSTEM = 0x19
CMD_FLOW = 0x31                     # what the dock sends on its own
CMD_FLOW_QUERY = 0x32               # and in answer to this, the same shape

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
PUMP_ARG = 0x3C                     # its fourth: the duty, 60 %; the modes all use it

LIGHT_ON, LIGHT_OFF = 0x01, 0x00   # the light frame's third byte
LIGHT_STATIC = 0x00                 # the first layer under an effect only the second has

SYSTEM_FILL = 0x04                  # 0x19's mode byte: the fill routine
FILL_ON_ARG = 0x50
FLOW_OK = 0x02                      # the flow meter's state byte: coolant flowing

FILL_FAN = 50                       # percent, for the whole routine
FILL_PUMP = "medium"                # 8 V, the voltage it pulses at
FILL_DUTY = 100                     # percent, not the modes' 60
FILL_CYCLES = 8
FILL_HOLDS = (0.5, 5.5, 2.5)        # stopped, running, stopped: seconds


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
    if FILL_PUMP not in names:
        out.append(f"{where}: pump_modes has no {FILL_PUMP!r}, which the fill routine runs at")
    light = data.get("light", {})
    effects = light.get("effects", [])
    if (len({e["name"] for e in effects}) != len(effects)
            or len({(e.get("code"), e.get("layer")) for e in effects}) != len(effects)):
        out.append(f"{where}: light effects repeat a name, or a code and layer")
    default = light.get("default", {}).get("effect")
    if effects and default not in {e["name"] for e in effects if "code" in e}:
        out.append(f"{where}: the light's default {default!r} isn't an effect with a code")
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
        self.pump_caution = {m["name"]: m["caution"] for m in data["pump_modes"] if m.get("caution")}
        light = data["light"]
        self.light_effects = tuple(DockLightEffect(e["name"], e["label"], e.get("own_colors", False)) for e in light["effects"])
        self._light_codes = {e["name"]: e["code"] for e in light["effects"] if "code" in e}
        self._light_layers = {e["name"]: e["layer"] for e in light["effects"] if "layer" in e}
        self._layered_units = tuple(u.casefold() for u in light.get("layered_units", ()))
        self.default_light = DockLight(light["default"]["effect"], light["default"]["color"])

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
        # Not LibreLPP's FE 33 00: that turns the light's second layer off.
        return frame(CMD_FLOW_QUERY)

    @override
    def init_frames(self) -> tuple[bytes, ...]:
        """The dock needs these before it takes anything else, and twice:
        the first pass is unreliable on a cold connection."""
        return (self.pump_frame(INIT_PUMP),
                frame(CMD_FAN, 0x01, INIT_FAN),
                self._light_base(self.default_light),
                frame(CMD_LIGHT_LAYER))          # LibreLPP's, as it sent it

    @override
    def init_trailer(self) -> bytes:
        return INIT_TRAILER

    def _layered(self, unit: str) -> bool:
        """Whether the unit advertising as `unit` has the light's second layer."""
        return any(u in unit.casefold() for u in self._layered_units)

    @override
    def light_effects_of(self, unit: str) -> tuple[DockLightEffect, ...]:
        layered = self._layered(unit)
        return tuple(e for e in self.light_effects if layered or e.name in self._light_codes)

    @override
    def light_frames(self, light: DockLight, unit: str) -> tuple[bytes, ...]:
        """On a unit with the second layer: that layer off (it overrides the
        first), the first, then the second again for an effect it has there.
        On one without: the first alone."""
        names = [e.name for e in self.light_effects_of(unit)]
        if light.effect is not None and light.effect not in names:
            raise ValueError(f"this dock ({unit or 'not yet seen'}) has no light effect "
                             f"{light.effect!r} (want one of {', '.join(names)})")
        base = self._light_base(light)
        if not self._layered(unit):
            return (base,)
        layer = self._light_layers.get(light.effect)
        over = () if layer is None else (frame(CMD_LIGHT_LAYER, LIGHT_ON, *light.rgb, layer),)
        return (frame(CMD_LIGHT_LAYER), base, *over)

    def _light_base(self, light: DockLight) -> bytes:
        if light.effect is None:
            return frame(CMD_LIGHT, LIGHT_OFF)
        code = self._light_codes.get(light.effect, LIGHT_STATIC)
        return frame(CMD_LIGHT, LIGHT_ON, *light.rgb, code)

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
            duty = "" if f[3] == PUMP_ARG else f" at {f[3]}%"
            return f"pump {self._names.get(f[4], f[4])}{duty}"
        if f[1] == CMD_FLOW_QUERY:
            return "flow query"
        if f[1] in (CMD_LIGHT, CMD_LIGHT_LAYER):
            what = "light" if f[1] == CMD_LIGHT else "light layer"
            if f[2] == LIGHT_OFF:
                return f"{what} off"
            codes = self._light_codes if f[1] == CMD_LIGHT else self._light_layers
            effect = next((n for n, c in codes.items() if c == f[6]), f[6])
            return f"{what} {effect} #{f[3]:02X}{f[4]:02X}{f[5]:02X}"
        if f[1] == CMD_SYSTEM and f[3] == SYSTEM_FILL:
            return "fill mode on" if f[2] else "fill mode off"
        return f.hex(" ")

    @override
    def prime_steps(self) -> tuple[DockStep, ...]:
        stopped = self.pump_frame(self.pump_off) if self.pump_off else frame(CMD_PUMP)
        running = frame(CMD_PUMP, PUMP_ON, FILL_DUTY, self._codes[FILL_PUMP])
        before, run, after = FILL_HOLDS
        cycle = (DockStep(stopped, before), DockStep(running, run), DockStep(stopped, after))
        return (DockStep(frame(CMD_SYSTEM, 0x01, SYSTEM_FILL, FILL_ON_ARG), 0.1),
                DockStep(self.fan_frame(FILL_FAN), 0.1),
                *cycle * FILL_CYCLES)

    @override
    def prime_end(self) -> bytes:
        return frame(CMD_SYSTEM, 0x00, SYSTEM_FILL)

    @override
    def flow_of(self, notification: bytes) -> bool | None:
        # Five bytes as it sends them (FE 31 05 <state> EF); eight, padded,
        # is the documented shape, so either is taken.
        f = bytes(notification)
        if (len(f) not in (5, FRAME_LEN) or f[0] != FRAME_START or f[-1] != FRAME_END
                or f[1] not in (CMD_FLOW, CMD_FLOW_QUERY)):
            return None
        return f[3] == FLOW_OK
