# The LPP cooling dock

The **Liquid Propulsion Package** is Eluktronics's external liquid cooler. No EC
register reaches it and no sysfs node describes it: it is a **Bluetooth LE
peripheral** advertising as `CoolingSystem`, spoken to over the Nordic UART Service.
It ships as two units, the LCT21001 and the LCT22002.

Its frames are [`lpp.py`](lpp.py), its data the family's `dock:` in
`config/brands/eluktronics/hydroc-16.yaml`. The link, the curves and the
connection events are the engine's, and hold for any dock:
[DESIGN.md §3.5](../../../docs/DESIGN.md#35-external-cooling-dock).

**Verified 2026-08-26** against a real dock: scan, connect, init, and fan control
confirmed *audibly* via `POST /api/lpp/set` (since replaced by dock profiles, `/api/lpp/profiles`)
with `bleak` 3.0.2.

## Protocol

| | |
|---|---|
| TX (write) | `6e400002-b5a3-f393-e0a9-e50e24dcca9e` |
| RX (notify) | `6e400003-b5a3-f393-e0a9-e50e24dcca9e` |

Frames are 8 bytes, `FE <cmd> … EF`:

| Command | Frame |
|---|---|
| Fan duty | `FE 1B 01 <0–100> 00 00 00 EF` |
| Pump mode | `FE 1C 01 3C <mode> 00 00 EF` (`3C`: duty, 60 %; mode: the voltage) |
| Pump off | `FE 1C 00 3C 03 00 00 EF` |
| Light: an effect in a colour (init: `00 B8 FF`, static) | `FE 1E 01 <R> <G> <B> <effect> EF` |
| Light off | `FE 1E 00 00 00 00 00 EF` |
| Light, second layer (LCT22002): an effect over the first / off | `FE 33 01 <R> <G> <B> <effect> EF` / `FE 33 00 00 00 00 00 EF` |
| Flow meter query / keepalive | `FE 32 00 00 00 00 00 EF` (answered `FE 32 05 <state> …`) |
| Fill mode on / off | `FE 19 01 04 50 00 00 EF` / `FE 19 00 04 00 00 00 EF` |
| Flow meter (RX) | `FE 31 05 <state> EF`: `02` flowing, anything else not |

**The pump codes are not in speed order.** `0` is High, `1` Max, `2` Low, `3` Medium.
Treating the byte as an ordered scale silently puts the dock in the wrong mode, because
it accepts any value without complaint. `config/` lists the modes lowest to highest
with their codes, and `lpp.py` maps names to codes; nothing should pass a raw integer.

The pump frame's duty and voltage bytes: `3C` is 60 % duty, and the mode byte is the
voltage (`0` 11 V, `1` 12 V, `2` 7 V, `3` 8 V). The voltages are not yet in config/
(`volts:`): not measured here.

**Pump off: `FE 1C 00 3C 03 00 00 EF`, measured 2026-12-16.** LibreLPP knows no off and
refuses pump codes outside 0-3. `tmp/lpp_pump_off_probe.py`, a listening test, found it:
byte 2 is "on" (`01`) in the pump frame, and `00` stops the pump, which ran again on the
next mode sent. Codes 4-7 and FF, and byte 3 other than `3C`, did nothing audible. In
config/ the mode is `{name: "off", stops: true}`, with no code. It is the lowest step.
A reconnect sends the init sequence, which runs the pump at medium.

## The init sequence

**The dock ignores everything until it has seen the init sequence**, and needs it twice —
the first pass is unreliable on a cold connection. The sequence ends with the literal
bytes `sw`, which are not a framed command.

**The trailing `sw` goes exactly once.** LibreLPP sends `init_cmds` (four framed
commands plus `sw`), then `init_cmds[:-1]` -- the four frames again, *without*
`sw`. We sent it on both passes. `sw` reads as *switch*, so a second one may
toggle the dock back out of the mode the first selected. Untested either way;
the asymmetry is reproduced because it is in the reference, not because we have
shown it matters.

Two corrections to an earlier, premature "verified" here. Connect + init + a
`re-applied fan …` log line is **not** evidence the dock acted: the NUS TX
characteristic is write-without-response, so a successful `send()` means "handed
to the adapter" and nothing more. Only a fan you can hear settles it.

And the first working test changed two things at once -- the init sequence
*and* bypassing a UI that staged changes behind an Apply button. Which of the two
was the fault is **not established**. The init change is correct regardless,
because matching the reference implementation exactly is the right default; but
it has not been shown to be the fix. The protocol notes here were derived entirely from reading
LibreLPP rather than from probing, which is why there was nothing to debug —
the same lesson as the lightbar and the TDP latch, for the third time.

**Writes are unacknowledged.** The TX characteristic is write-without-response, so
success means "handed to the adapter", never "the dock acted on it". The dock
service's `status()` reports `verified: false` and the UI says so, rather than
implying a readback this transport cannot provide.

## The fill routine

**The fill routine** (the G1 manual's "Liquid Injection Mode"; the G2's
priming) pushes air out of the loop: fill mode on, fan 50 %, then eight
cycles of pump stopped 0.5 s, pump at 8 V and **100 %** duty 5.5 s, stopped
2.5 s, then fill mode off: about 68 s. The routine, `0x19`, the flow meter and the
pump frame's duty and voltage bytes are documented by
[watercooler-manager](https://github.com/tomups/watercooler-manager) and Uniwill
Control Utility, both GPL-3.0, for the same dock (LCT21001 and LCT22002). Only the facts are
used, none of their code.

## The light

`dock.light` in config/ lists the effects, each with its first-layer `code` and, for a
unit with a second layer, its `layer` (static `0`; breathe, rainbow, breathe rainbow
`1`-`3` on both; spiral, rotating rainbow, fast colour wave `4`-`6` on the second only;
`own_colors` for those that ignore the colour), and the default the connect sequence
sends.

The LCT22002's light has a second layer (`0x33`) that overrides the first. On a G2's
LCT22002 the first layer alone ran an effect on one of its two lights while the other
only took the colour (2026-12-17), so an effect goes on both, after the second is
cleared. `layered_units` names the units that have it; the dock link reads the unit's
advertised name from BlueZ on connect (`bluetoothctl info`) and keeps it in the dock's
state (`engine/lpp/state.py`), and only such a unit is offered or sent the second layer.

LibreLPP's keepalive, `FE 33 00 …`, is that layer off, so it stopped any effect within
30 s: the keepalive asks the flow meter (`FE 32`) instead, as watercooler-manager does.
The connect sequence still sends LibreLPP's frames as they were, and what the user chose
follows it. All of this is documented by watercooler-manager and Uniwill Control Utility,
facts only; the two layers were seen on the G2's dock, the frames otherwise not yet
measured here.

`0x1E` is the light, per the references: `FE 1E 01 <R> <G> <B> <mode> EF`, modes
static, breathe, colourful, breathe colour (`00`-`03`). The init frame sets it to
`00 B8 FF`, static.

## Connecting

**This dock stops advertising once it has been connected and then dropped.**
That is device behaviour, not a bug in anything, and it has a sharp consequence:
after the link closes for any reason, a plain BLE scan can never find the dock
again. It looks exactly like the dock being powered off, and the obvious remedy
-- power cycle it -- works, which is how the real cause stayed hidden.

`BleakClient.connect()` does not help either: bleak needs the device present in
BlueZ's discovered-object tree and reports `Device ... was not found` for a
cached-but-silent peripheral. **`bluetoothctl connect <addr>` does**, because
BlueZ opens a *directed* connection from its own cache. Once BlueZ holds the
link, bleak attaches to it normally. This is why the dock service's connect order
ends in a directed BlueZ connect (DESIGN.md §3.5). Without that last step every
restart, every reboot and every update needed a physical power cycle of the dock.

Related: a cached address is not a reachable device. `bluetoothctl devices`
keeps entries long after the peripheral has gone silent, so "BlueZ knows it"
must never be read as "we can connect to it".

`DockLink._load_state` (`engine/lpp/service.py`) reads only its own state (curves,
light, the dock's address): LibreLPP's `state.json`, a fixed fan and pump, is not
taken in, so its settings are set again on the Cooling page. Another program holding
the link (LibreLPP's daemon) has to be stopped.

## What it sends back

**The RX channel is mixed.** ASCII (`sw` → `"MCU F/W Version: 2.0.0.4"`) is
interleaved with framed replies (`FE 31 05 02 EF`, opcode `0x31`), and notifications
can arrive **fragmented**. Any parser must reassemble on `FE`…`EF`.

**`0x31` is the flow meter, not the pump's state.** The pump-off probe read `01` just
after the pump stopped and `02` when it ran again, and took that for on/off. The
references read the fourth byte as flow: `02` coolant flowing, anything else not. On
2026-12-16 the dock reported `01`, `03`, `01`, `04` over 30 s with the pump on low
and nothing sent but fan steps, then shut itself off with its lights flashing: the
manual's "Flow State Error". The service logs each change of flow to the journal,
and the UI shows it beside the connection. Still to probe: the ASCII console (`?`,
`help`), carefully, because it drives a pump.

**Still unknown:** what else the dock sends back on the RX characteristic — but it is
worth decoding, and the maker's Windows app says so. `GamingCenter3_Cross.dll` (UTF-16
strings; ASCII `strings` misses them entirely) contains:

```
CoolingSystem LCT21001           full advertised name; LCT21001 is the pump model
strPumpStatus / strPumpStatusErr the Windows app READS pump status
LCPUMP_DUTY                      pump has a duty value, not only four modes
LiquidCoolingAutoModeSupport     an auto mode we do not implement
IsLC_BT_PumpCtrl                 confirms Bluetooth, not USB
```

So the dock reports state and the RX channel is where it arrives. The DLL itself
is a dead end for the format: it is .NET Native (AOT-compiled, no IL to
decompile) and the NUS GUIDs appear nowhere in it, as strings or as `Guid` byte
layout — the BLE plumbing is built at runtime or lives in a WinRT component.

The dock service keeps the last 40 notifications with timestamps
(`status()["notifications"]`), so that channel is an open question with data
rather than a dropped one. Correlating those against commands we send is a
much cheaper route to the format than disassembly.

`LiquidCoolingAutoModeSupport` suggests the dock may have an auto mode of its own.
The app doesn't use it: the curves are the server's, and the dock only ever sees the
fan and pump frames it already takes.

## Credit

The frame layout, service UUIDs and pump encoding were established by
[LibreLPP](https://github.com/Sebastian-Alexis/LibreLPP) (MIT, Copyright (c) 2024 sra),
which reverse-engineered them from the maker's Windows app. `lpp.py` is an
independent implementation against those facts, not a copy of that code, but the
knowledge is theirs and this project would not otherwise have had it.

The fill routine, the `0x19` system command, the flow meter (`0x31`, `0x32`), the pump
frame's duty and voltage bytes, the light's effects and off, and its second layer
(`0x33`) are documented by [watercooler-manager](https://github.com/tomups/watercooler-manager)
and Uniwill Control Utility, both GPL-3.0: only those facts are used, none of their code.
