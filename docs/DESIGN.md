# HydroControl — design

**Scope:** Linux control for laptops, with each machine described apart from
the application: its data in `config/`, its code in `vendors/`. This file is
what holds whatever the machine: the rules, the devices beyond the EC, the
volatility model, and how the application is put together.

**What lives where:**

| | |
|---|---|
| this file | the rules for every machine, and how the application is put together |
| [`docs/declarative-vendors.md`](declarative-vendors.md) | how a machine is described: data in `config/`, one class per variant in `vendors/` |
| `config/` | what each register means on each machine, with a description on every field |
| `vendors/chassis/<chassis>/README.md` | what is known about a chassis: its driver, how its EC is reached, and the corrections that cost the most to learn ([Uniwill](../vendors/chassis/uniwill/README.md)) |
| `vendors/brands/<brand>/README.md` | each machine: what works on it, and its own traps ([Eluktronics](../vendors/brands/eluktronics/README.md)) |

Sections 2, 3.8, 4.1–4.2 and the EC half of 5 were about one chassis, and
moved to its README; the numbers that stay are unchanged, so references to
them still hold.

---

## 1. Two rules that govern everything

**Resolve, never hardcode.** `hidraw*` and `hwmon*` indices are assigned at
enumeration/probe order and change across reboots and USB changes. Hardcoding either is
the single most common source of "works sometimes" bugs — it cost this project weeks on
the chin bar.

| Surface | Resolve by |
|---|---|
| Chin bar | hidraw whose `uevent` contains `0000048D:00007001` |
| Keyboard | USB VID/PID `048d:600b` |
| Fans & temps | hwmon by the `name` the platform driver gives it |
| Platform toggles | the platform device's ACPI-derived name, which is stable |

**Almost nothing persists.** The EC keeps most settings — the performance mode,
and on some machines the charging profile and the power limits — in volatile
state that clears on every power cycle. This is not a
detail — it is the reason the application must be a daemon rather than a settings panel.
See §5.

---

## 3. Feature surface — the devices beyond the EC

What a machine's EC does — power limits, battery, fans, performance modes — is
its class's in `vendors/`, with its data in `config/`
([`declarative-vendors.md`](declarative-vendors.md)), and what was learned
about it is in its chassis's README. Below are the devices that are parts, not
a machine: the same controller behaves the same in any laptop that has it.

---

### 3.3 Chin bar RGB ✅ ITE 8233 only

8-byte feature reports, `HIDIOCSFEATURE(9) = 0xC0094806`, report-id `0x00` prefixed.
Protocol matches tuxedo-drivers `ite_8291_lb.c` and OpenRGB MR 3166. Setting colour or
brightness turns the bar on; no commit needed.

Packet shape: `08 <variant> <mode> <speed> <bri> <colour source> <dir> 00`, variant `22`
for PID `7001` (`02` = `6010`, `21` = `7000`). All modes below were observed on the bar
with `lb_mode_probe.py`; tuxedo-drivers implements **only** static for `7001` and returns
`-ENOSYS` for the rest, so the mode codes came from the `7000` table and the behaviour
column is ours.

| Effect | Packet | Colour | Verified |
|---|---|---|---|
| Static | `14 00 01 R G B 00 00` then `08 22 01 01 <bri> 01 00 00` | slot 1 | **Yes** |
| Breathing | 8 × `14 00 <n> R G B 00 00` then `08 22 02 <speed> <bri> 08 00 00` | colour list | **Yes** |
| Wave | `08 22 03 <speed> <bri> 01 00 00` | own colours | **Yes** |
| Clash | `14 00 01 R G B 00 00` then `08 22 04 <speed> <bri> 01 00 00` | slot 1 | **Yes** |
| Catchup | `08 22 05 <speed> <bri> 01 00 00` | own colours | **Yes** |
| Flash | `08 22 11 <speed> <bri> <src> <dir> 00` | — | **No — dead** |
| Off | `12 00 03…` → `08 05…` → `08 01…` → `1A…01` | — | **Yes** |

`bri` 0–100, `speed` 1–10 (1 fastest). Single-zone — no per-pixel. No flash-persist
command exists.

**Speed runs backwards on the wire** — `0x01` is fastest, `0x0a` slowest, per
tuxedo-drivers' own comment. The UI presents the usual slower→faster direction and
inverts at the boundary (`toWireSpeed`). The keyboard library documents only a `0-10`
range and never states a direction, so `KB_SPEED_INVERTED` carries the assumption that
it matches the bar. **Unconfirmed** — if a higher setting makes the keyboard slower,
flip that one constant.

**The colour-source byte decides whether an effect animates at all.** Breathing under
source `01` renders as a solid unchanging colour — indistinguishable from Static — and
only animates under `08`, the 8-entry colour list. To breathe in one chosen colour,
write that colour to all eight slots. `rgb.chinbar` shipped `08 22 02 <speed> <bri> 00`
for months: source `00` animates, but no palette write ever happened, so the colour
swatch did nothing and a beta tester reported it. The table above already said `08`;
the code did not match the table.

Wave and catchup run their own colours and ignore anything written to the palette — the
same note tuxedo-drivers makes for `7000` ("no color is available for mode").

**Flash (`11`) is dead on this PID.** Probed at sources `01` and `08` and directions
`00`/`01`/`02`: the bar switches off every time. Upstream implements it only for `6010`.
Removed from `LB_MODES` and from the UI rather than left as a button that does nothing.

The maker's Windows app's effect set is `[1, 2, 3, 5, 9, 13, 32]` from `RGBKeyboard.reg`
`save_effect` values. Mapping those to firmware modes is open.

---

### 3.4 Keyboard RGB ✅ complete

USB `048d:600b` via libusb (`ite8291r3`). 9 firmware effects; user mode `0x33` gives
static colour and **per-key** control over a 6×21 matrix; brightness 0–50.

**Persistence solved:** the `save` flag writes to the controller's onboard storage, so
colours survive power loss and are restored by the keyboard before userspace starts.
`restore_palette()` resets to the ITE factory palette.

**`ite8291r3-ctl` is an unpinned dependency with a breaking API change in it.** Two
tester reports came from this one library, and both were invisible on the development
machine:

| | 0.3 | 0.4 |
|---|---|---|
| Handle | `ite8291r3(usb_channel(dev, ep))` | `ite8291r3(dev, ep, traffic_callback)` |
| `usb_channel` | present | **removed** |
| `get()` | `get(loc=None)` | `get(loc, traffic_callback)`, both required |
| `PRODUCT_IDS` | `[6004, CE00]` | `[6004, 6006, CE00]` |

`0x600B` is in **neither**, so the library's own `get()` can never find this keyboard —
it also insists on `bcdDevice == REV_NUMBER`. We therefore do not call `get()` at all:
`_get_ite_device` finds the device itself and `_ite_handle` builds the handle by
capability probe (`hasattr(_ite, "usb_channel")`) rather than version string. The two
transports are equivalent — 0.4 merely inlined what `usb_channel` wrapped.

The development machine had a **hand-patched 0.3** with `0x600B` appended to
`PRODUCT_IDS`, which is why detection worked here and nowhere else. Do not patch a
dependency in place to make something work; the patch does not ship. `doctor` now prints
the installed version beside the keyboard check, because "which version" is the first
question every time.

**Limitation:** `set_effect` takes a palette index, not RGB — firmware effects are limited
to eight named colours plus random. Per-key mode is unrestricted RGB. Arbitrary colour in
an *animated* effect means driving per-key frames from the host on a timer, which is a
different mechanism rather than a missing parameter.

---

### 3.5 LPP cooling dock ✅ verified on hardware

The **Liquid Propulsion Package** is an external liquid cooler and the only surface in
this project that is not part of the laptop. No EC register reaches it and no sysfs node
describes it: it is a **Bluetooth LE peripheral** advertising as `CoolingSystem`, spoken
to over the Nordic UART Service.

| | |
|---|---|
| TX (write) | `6e400002-b5a3-f393-e0a9-e50e24dcca9e` |
| RX (notify) | `6e400003-b5a3-f393-e0a9-e50e24dcca9e` |

Frames are 8 bytes, `FE <cmd> … EF`:

| Command | Frame |
|---|---|
| Fan duty | `FE 1B 01 <0–100> 00 00 00 EF` |
| Pump mode | `FE 1C 01 3C <mode> 00 00 EF` (`3C`: duty, 60 %; mode: the voltage) |
| Light: an effect in a colour (init: `00 B8 FF`, static) | `FE 1E 01 <R> <G> <B> <effect> EF` |
| Light off | `FE 1E 00 00 00 00 00 EF` |
| Light, second layer (LCT22002): an effect over the first / off | `FE 33 01 <R> <G> <B> <effect> EF` / `FE 33 00 00 00 00 00 EF` |
| Flow meter query / keepalive | `FE 32 00 00 00 00 00 EF` (answered `FE 32 05 <state> …`) |
| Fill mode on / off | `FE 19 01 04 50 00 00 EF` / `FE 19 00 04 00 00 00 EF` |
| Flow meter (RX) | `FE 31 05 <state> EF`: `02` flowing, anything else not |

**The fill routine** (the G1 manual's "Liquid Injection Mode"; the G2's
priming) pushes air out of the loop: fill mode on, fan 50 %, then eight
cycles of pump stopped 0.5 s, pump at 8 V and **100 %** duty 5.5 s, stopped
2.5 s, then fill mode off: about 68 s. The dock service runs it as a task; the
curves send nothing while it does and take over again however it ends. The
routine, `0x19`, the flow meter and the pump frame's duty and voltage bytes
(`0` 11 V, `1` 12 V, `2` 7 V, `3` 8 V) are documented by
[watercooler-manager](https://github.com/tomups/watercooler-manager) and Uniwill
Control Utility, both GPL-3.0, for the same dock (LCT21001 and LCT22002). Only the facts are
used, none of their code. The voltages are not yet in config/ (`volts:`): not
measured here.

**The pump codes are not in speed order.** `0` is High, `1` Max, `2` Low, `3` Medium.
Treating the byte as an ordered scale silently puts the dock in the wrong mode, because
it accepts any value without complaint. `lpp.PUMP_MODES` maps names to codes; nothing
should pass a raw integer.

**The dock ignores everything until it has seen the init sequence**, and needs it twice —
the first pass is unreliable on a cold connection. The sequence ends with the literal
bytes `sw`, which are not a framed command.

**Writes are unacknowledged.** The TX characteristic is write-without-response, so
success means "handed to the adapter", never "the dock acted on it". `status()` reports
`verified: false` and the UI says so, rather than implying a readback this transport
cannot provide. The dock does send notifications on RX, but nothing is known about their
payload — the most recent frame is surfaced in status so that channel is an open question
with data rather than a dropped one.

**Architecture: a service in the server, on its own thread.** `hydroc.lpp.service`'s
`DockService` is one of `hydroc-server`'s services (§6). It runs the BLE link on a thread
with its own asyncio loop, and `/api/lpp/*` runs each request on that loop
(`DockService.call`). Until 2026-12-16 it was a separate unit, `hydroc-lpp`, reached over a
Unix socket. The reasons for that hold, and the thread keeps them: `bleak` is async and the
HTTP server is synchronous, so the link has its own loop, and a scan or reconnect backoff
waits there, not in a request or under the EC lock. The dock is optional hardware, so
`bleak` is imported only when config/ gives the machine a dock. One owner per device —
the same rule the chin bar follows — is the server's: a second copy can't bind its port
and stops before starting anything. With no dock in config/, no `bleak`, or
`HYDROC_LPP=off` in the server's environment there's no link, the UI hides the section,
and nothing else degrades.

**Connected or not is an event, and it decides the cooling.** `hydroc/lpp/events.py`
watches the kernel's Bluetooth links (`/sys/class/bluetooth/hci0:<handle>`, a uevent
when one is made or lost). It then asks BlueZ which devices are connected, and the dock
adapter whether one of them is the dock: by the address the dock service saved, or by name.
While it is connected the machine is on the dock's cooling, which the family's `dock:`
names (`cooling: water`); otherwise it is on air. This is independent of the dock service: it
follows the link, not `bleak`.

**Verified 2026-08-26** against a real dock: scan, connect, init, and fan control
confirmed *audibly* via `POST /api/lpp/set` (since replaced by dock profiles, `/api/lpp/profiles`)
with `bleak` 3.0.2.

Two corrections to an earlier, premature "verified" here. Connect + init + a
`re-applied fan …` log line is **not** evidence the dock acted: the NUS TX
characteristic is write-without-response, so a successful `send()` means "handed
to the adapter" and nothing more. Only a fan you can hear settles it.

And the first working test changed two things at once -- the init sequence below
*and* bypassing a UI that staged changes behind an Apply button. Which of the two
was the fault is **not established**. The init change is correct regardless,
because matching the reference implementation exactly is the right default; but
it has not been shown to be the fix. The protocol notes below were derived entirely from reading
LibreLPP rather than from probing, which is why there was nothing to debug —
the same lesson as the chin bar and the TDP latch, for the third time.

Two operational notes. `bleak` must be importable **by root**: the server runs
under systemd, so a `--user` install is invisible to it (DESIGN.md §4.4). And
`DockLink._load_state` reads only its own state (curves, light, the dock's
address): LibreLPP's `state.json`, a fixed fan and pump, is not taken in, so
its settings are set again on the Cooling page.

**The light: the system's, off, or an effect.** The family's `dock.light` lists the
effects, each with its first-layer `code` and, for a unit with a second layer, its
`layer` (static `0`; breathe, rainbow, breathe rainbow `1`-`3` on both; spiral, rotating
rainbow, fast colour wave `4`-`6` on the second only; `own_colors` for those that ignore
the colour), and the default the connect sequence sends. The dock ships as two units:
the LCT21001, and the LCT22002, whose light has a second layer (`0x33`) that overrides
the first. On a G2's LCT22002 the first layer alone ran an effect on one of its two
lights while the other only took the colour (2026-12-17), so an effect goes on both,
after the second is cleared. `layered_units` names the units that have it; the dock
link reads the unit's advertised name from BlueZ on connect (`bluetoothctl info`) and
keeps it in the dock's state (`hydroc/lpp/state.py`), and only such a unit is offered or sent the second layer.
LibreLPP's keepalive, `FE 33 00 …`, is that layer off, so it stopped any effect within
30 s: the keepalive asks the flow meter (`FE 32`) instead, as watercooler-manager does.
The connect sequence still sends LibreLPP's frames as they were, and what the user chose
follows it. All of this is documented by watercooler-manager and Uniwill Control Utility,
facts only; the two layers were seen on the G2's dock, the frames otherwise not yet
measured here. The user's choice (`hydroc/lpp/light.py`) is kept in the dock's state as `{"effect", "color"}`: `system`
sends nothing beyond the connect sequence; anything else is sent when set and again
after every connect, so it can be chosen while the dock is away. Handing it back sends
the default once, as the curves do. The Lighting page sets it (`POST /api/lpp/light`).

**Fan and pump: the system's, or a curve the server follows.** Each is independently
`null` (the system's) or a curve, `{"points": [[°C, value], ...], "hysteresis_c": n}`:
30-100 °C in whole degrees, 1-16 points, the value a fan % or a pump mode, never falling
as the temperature rises (`hydroc/lpp/curves.py`, pure). The system's sends nothing after
the connect sequence. The dock never reports its state, so "the system's" can only mean
"what the connect sequence set, or what other software sent since". Handing a device back
sends the connect default once, so it doesn't keep the curve's last value. A curve is
followed against the hotter of the CPU and GPU, the same reading the telemetry uses
(`hardware.reader("sensors")`), every `FOLLOW_SECONDS` (2 s). Temperature has no event to
wait for, so this is the one timer the dock service keeps. A frame goes out only when what the
curve says changes. The fan interpolates between points. The pump holds each point's mode
up to the next point: its modes are steps, and nothing is known about values between
them. Hysteresis is the curve's own: the temperature it reads by rises at once but falls
only once the real one is `hysteresis_c` below it, so a value set on the way up is held
until the temperature has fallen that far. The Windows app's
`LiquidCoolingAutoModeSupport` (below) suggests the dock may have an auto mode of its
own. This doesn't use it: the curve lives here, and the dock only ever sees the fan and
pump frames it already takes.

**Pump off: `FE 1C 00 3C 03 00 00 EF`, measured 2026-12-16.** LibreLPP knows no off and
refuses pump codes outside 0-3. `tmp/lpp_pump_off_probe.py`, a listening test, found it:
byte 2 is "on" (`01`) in the pump frame, and `00` stops the pump, which ran again on the
next mode sent. Codes 4-7 and FF, and byte 3 other than `3C`, did nothing audible. In
config/ the mode is `{name: "off", stops: true}`, with no code. It is the lowest step. A
curve may use it only at its cool end, must not end on it, and must start the pump again
by 75 °C (`PUMP_OFF_MAX_C`). The page checks this as the curve is dragged and
won't send a curve that breaks it; the server refuses one anyway. A stopped pump nobody is watching is started again (the
dock's default) when the temperature can't be read or the service stops: SIGTERM
cancels the server so the stop path runs. A crash still leaves it as it was until the
restart (10 s later) reconnects. A reconnect sends the init sequence, which runs the
pump at medium.

**The trailing `sw` goes exactly once.** LibreLPP sends `init_cmds` (four framed
commands plus `sw`), then `init_cmds[:-1]` -- the four frames again, *without*
`sw`. We sent it on both passes. `sw` reads as *switch*, so a second one may
toggle the dock back out of the mode the first selected. Untested either way;
the asymmetry is reproduced because it is in the reference, not because we have
shown it matters.

**Still unknown:** what the dock sends back on the RX characteristic — but it is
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

`lppd` now keeps the last 40 notifications with timestamps
(`status()["notifications"]`). Correlating those against commands we send is a
much cheaper route to the format than disassembly.

**This dock stops advertising once it has been connected and then dropped.**
That is device behaviour, not a bug in anything, and it has a sharp consequence:
after the link closes for any reason, a plain BLE scan can never find the dock
again. It looks exactly like the dock being powered off, and the obvious remedy
-- power cycle it -- works, which is how the real cause stayed hidden.

`BleakClient.connect()` does not help either: bleak needs the device present in
BlueZ's discovered-object tree and reports `Device ... was not found` for a
cached-but-silent peripheral. **`bluetoothctl connect <addr>` does**, because
BlueZ opens a *directed* connection from its own cache. Once BlueZ holds the
link, bleak attaches to it normally.

So the connect order is: `HYDROC_LPP_MAC` -> the remembered address -> whatever
BlueZ already knows -> a scan -> **a directed BlueZ connect, then attach again**.
Without that last step every restart, every reboot and every update
needed a physical power cycle of the dock.

Related: a cached address is not a reachable device. `bluetoothctl devices`
keeps entries long after the peripheral has gone silent, so "BlueZ knows it"
must never be read as "we can connect to it".

**Credit.** The frame layout, service UUIDs and pump encoding were established by
[LibreLPP](https://github.com/Sebastian-Alexis/LibreLPP) (MIT, Copyright (c) 2024 sra),
which reverse-engineered them from the maker's Windows app. the dock's adapter in `vendors/` is an
independent implementation against those facts, not a copy of that code, but the
knowledge is theirs and this project would not otherwise have had it.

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

**LPP RGB.** `0x1E` is the light, per the references: `FE 1E 01 <R> <G> <B> <mode> EF`,
modes static, breathe, colourful, breathe colour (`00`-`03`). The init frame sets it
to `00 B8 FF`, static. Nothing here drives it yet.

---

### 3.9 Power Saver ✅ verified on hardware — Linux-only, not from the maker's app

Measured on one machine, under CachyOS; the levers are generic Linux ones.

`power_saver: auto | on | off` (default `auto`): on unplug, a bundle of levers chosen
by measurement; on plug-in, everything given back. `hydroc/battery/powersaver.py`, driven by
hydroc-server's power watcher, a subscriber to `hydroc/battery/events.py` (§6, rule 5).

**Measured first, with `tools/power_saver_probe.py`** (on battery, each lever added in turn,
system watts from `current_now × voltage_now`, 2026-10-19):

| Lever | Idle | Video | In? |
|---|---|---|---|
| Baseline | 24.3 W | 37.3 W | |
| Audio codec `power_save` | −1.0 | −0.2 | only from 0 — see below |
| Wi-Fi power save | −1.0 | −0.7 | yes |
| PCI runtime PM `on` → `auto` | **−2.6** | **−2.0** | yes |
| Stop `nvidia-persistenced` | +0.3 | 0.0 | **no** |
| EC PL1 15 / PL2 25 / PL4 60 | +0.1 | +0.1 | **no** — never binds at these loads |
| Brightness 100 % vs low | +4.5 | +5.6 | cap at 50 %, never raise |

Also: power-profiles-daemon to `power-saver`, and lights off (battery lighting is
forced to `off` while engaged).

**The RTX was in runtime D3 for 100 % of both runs**, with Xwayland and Firefox's
decoder holding it open and `nvidia-persistenced` running. Fine-grained RTD3 works,
so taking the RTX out of the session (Hyprland on the iGPU only, a logout) buys
nothing for browsing and video. It is *watched* instead: its `runtime_status` is
read whenever the Battery page asks — which, unlike `nvidia-smi`, never wakes it — and the UI says when
it is awake on battery, and why, the first cause that applies: the driver has runtime D3 off
(`/proc/driver/nvidia/gpus/<bdf>/power` says "Disabled by default", as on the G2 with
driver 620, so nothing else matters), a display is lit on one of its own outputs (an HDMI
port wired to it), or the processes holding it open. ~29 W was seen with it at P0.
HyDE's `uwsm/env.d/01-gpu.sh` sets `__GLX_VENDOR_LIBRARY_NAME=nvidia` and
`VK_LAYER_NV_optimus=1` on hybrid setups, steering GL and Vulkan apps to it — the
first place to look when it wakes.

**Rules it keeps:**

- *Refresh rate is not touched.* hyprmoncfg owns it and would fight a change; the
  UI says when the panel is above 60 Hz.
- *A change the user made on battery is theirs.* Brightness and the platform profile
  are restored only if they still hold what Power Saver set (the batterylight rule).
- *Do not fight the distribution.* CachyOS's `20-audio-pm.rules`
  (`cachyos-settings`) sets `snd_hda_intel power_save=10` on unplug and `0` on AC.
  Power Saver overwriting it with 1 raced the rule at unplug and re-asserted against
  it every minute. It now moves the value only from 0. Which also means the probe's
  −1.0 W was 10 → 1 — with nothing playing the codec sleeps under either: noise.
- *Resume undoes things silently.* While engaged, audio, Wi-Fi and PCI are
  re-asserted every 60 s — never brightness or the profile.

State lives in `/run/hydroc/power-saver.json`, cleared on reboot along with every
lever it records, so the two cannot disagree. Verified: engage and release on the
hardware, release after a server restart mid-battery, and lights restored to the
keyboard's previous level.

---

### 4.3 An unprivileged check is UNKNOWN, not FAILED

The desktop window runs as the user; the daemon runs as root. `diagnose()` was
being run from both, and every check that needs root — opening the ITE 8291 over
libusb, reaching the EC — fails as the user. Reported verbatim, that told someone
their keyboard library was unavailable when it was installed, current and
working, and sent them to reinstall a package that was never the problem.

The failure mode is worth naming because it is not a wrong check, it is a check
answering a different question than the one being asked. "Can *this process*
open the keyboard" is not "is the keyboard working".

`diagnose()` now marks such checks `needs_root`, and when the caller is not root
they come back `unknown`: no remedy, no repair action, excluded from the failure
count. `doctor` prints them as `SKIP` and says how many were skipped; the health
banner and the desktop launch page both ignore them. `keyboard_available()` also
names a permission error as a permission error rather than as absence.

Diagnostics that overstate their reach are worse than no diagnostics: a missing
feature is discoverable, but confident wrong advice costs the user real time.

---

### 4.4 How the daemon is started changes what it can import

`ite8291r3-ctl` lives in a pipx venv under the user's home. `kbctrl.hardware`
(now `hydroc/lighting/keyboard.py`) found it by searching `$HOME` and `~$SUDO_USER` — which works under `sudo`, and
fails under systemd, where `HOME=/root` and `SUDO_USER` is unset.

Nothing about the machine changed. The *launch path* changed: the desktop app
starts the daemon with `pkexec systemctl start hydroc-server` instead of
`sudo python3 -m hydroc.server`. Same machine, same library, same user — and
`HAS_ITE` went from True to False, reporting "ite8291r3_ctl not installed" while
the library sat in `/home/<user>/.local/share/pipx/`.

The advice that failure produced — reinstall it — could never have helped, since
the process was only ever looking in `/root`.

Root can read every home, so the search now covers `$HOME`, `/root`,
`~$SUDO_USER` and every `/home/*`, de-duplicated. Verified by running with
`HOME=/root` and `SUDO_USER` unset, which is precisely what systemd provides.

**The general shape:** a dependency resolved relative to the invoking user is a
dependency that changes with the launcher. Adding a second way to start the
daemon silently added a second environment for every path lookup in it. Anything
resolved from `$HOME`, `$USER`, `$XDG_*` or `$SUDO_USER` should be assumed
launcher-dependent until tested under each launcher.

---

## 5. Volatility model — the reason this is a daemon

| Setting | Storage | Survives power cycle? |
|---|---|---|
| Keyboard effect / per-key | 8291 onboard flash (`save=1`) | **Yes** — restored by the keyboard itself |
| Chin bar colour/effect | 8233 RAM | No — saved in the profile and re-sent by `hydroc.cli apply` |
| LPP fan / pump | dock RAM | No — the server's dock service re-sends intent on every reconnect |
| EC settings | EC RAM | Mostly no — each chassis's README says which, as measured |

The maker's Windows software solves this with a background service whose job is
re-applying EC settings at boot. That is not installer scaffolding; it is
load-bearing, and HydroControl has the equivalent: the server's `apply` service, once
at boot and after every resume (`hydroc/apply.py`).

---

## 6. Application architecture

As built:

| Piece | Runs as | What it does |
|---|---|---|
| `hydroc-server` (`hydroc/server/`) | root, systemd, enabled at boot | The one process that touches the hardware: EC, hidraw, libusb, driver sysfs and the dock's BLE link. Serves the page (`web/legacy/` at `/`, and the Svelte build `web/dist/` at `/next/` while sections move over) and a loopback API on `127.0.0.1:8781` (FastAPI on uvicorn). Its jobs are services inside it, below. |
| desktop app (`desktop/window/`) | user | A GTK4 + WebKitGTK window on the same UI. Starts or repairs the daemon through pkexec, without blocking the window. |
| tray icon (`desktop/tray/`) | user, XDG autostart | A StatusNotifierItem with a `com.canonical.dbusmenu` menu, over Gio alone (no toolkit): the figures in its tooltip and, live, in its menu (changed in place by ItemsPropertiesUpdated; `enabled` always sent, as Plasma applies only the properties sent), the presets in its menu, through the daemon's API. One per session (`com.eluktronics.HydroControl.Tray` on the session bus). |
| `hydroc.cli` (`hydroc/cli/`, on Typer) | either | status · state · telemetry · drift · apply · doctor · locks · icc · profile; a module per concept, the root app built from a table of commands (`hydroc/cli/app.py`). The service never imports it. |

**One process, separate services.** What the server does on its own is a `Service`
(`hydroc/core/services.py`), started in order, stopped in reverse, and reported at
`GET /api/services`. One that fails to start is logged and reported; the others run.

| Service | Where | What it does |
|---|---|---|
| `apply` | `hydroc/apply.py` | The saved settings into the hardware: once a boot (a mark in `/run/hydroc` stops a restart doing it again) and after every resume (§5). On the events hub's worker, ahead of what acts on the hardware. |
| `tokens` | `hydroc/security/apitoken.py` | The app's API token. |
| `profile-button` | `hydroc/performance/button.py` | The keyboard's profile key. |
| `lock-keys` | `hydroc/keyboard/lockkeys.py` | Num and Caps Lock as a desktop session starts. |
| `presets` | `hydroc/performance/service.py` | Presets that follow the cooling and the power source. |
| `power` | `hydroc/battery/watcher.py` | Power Saver and lighting on battery. |
| `dock` | `hydroc/lpp/service.py` | The LPP dock's BLE link, on its own thread and loop (§3.5). |
| `events` | `hydroc/core/events.py` | Kernel uevents and logind's wake-ups, for the services above. Last, so their subscriptions are in place when it first reads. |

**The HTTP surface.** `hydroc/server/` is a FastAPI app over one `Daemon`
(`daemon.py`): the hardware, the saved profile and every service, built once
by `main.py` and given to each route. What it keeps is in the machine's
store (below), each change in one transaction, since a route may change
the profile while an event does too. The routes
are thin, a module per part
of the machine in `routes/`; what they do is in the services (`FanService`,
`PresetService`, `PowerWatcher`, the dock's link), so the button, the events
and a request all change the machine the same way. Every route runs through
one route class (`routing.py`): the guard first (`guard.py`: Host and Origin,
the token, the firmware gate), so no route can be added without it; a body
not what the route takes is a 400 saying what was wrong, and a route that
fails is a 500 naming the error, with its traceback in the journal. Ahead of
routing, every request, the page and the readings included, passes the Host
check (`HostCheck`), so a page on a name rebound to 127.0.0.1 can read
nothing either. `main.py`
binds the port before anything else starts, so a second copy changes nothing.

**Its log, in the app.** Beside the journal's handler, `hydroc/support/logs.py`
keeps the last 5000 lines in memory (`logs.recent`). `GET /api/logs/stream` serves
them as Server-Sent Events: the kept lines after `?after=<run>-<seq>` (or a
reconnecting client's `Last-Event-ID`), then each new one as it's logged, pushed to
the client rather than asked for. Each listener has its own queue and misses lines
if it stops reading; the log never waits for it. The id names the server's run,
since the sequence restarts with it. The route is gated like a POST (Host/Origin
and the app token): the log names devices, paths and errors. The token goes in its
header, so the page reads the stream with `fetch()`, not `EventSource`.

**What it tells every client.** `GET /api/events` is the one stream every
client reads (FastAPI's own Server-Sent Events, `EventSourceResponse`); no
client asks on a timer. Each event is one of three records, told apart by
`kind` (`hydroc/server/models/events.py`), so both generated clients type
the union:

- `telemetry`: the readings, as `/api/telemetry` serves them;
- `stats`: the figures `?stats=a,b` names (as `/api/stats`), for whoever
  asked;
- `changed`: which parts of the machine changed (`system`, `performance`,
  `fans`, `dock`, `lighting`, `battery`, `desk`: the routers' tags), and
  why. A client fetches those parts again.

Everything has changed on connecting. After that, a part has changed when:
- a POST through its router went through (with `system`: the routing class
  tells, `routing.py`, so no route is left out);
- a mark in the readings moved (`feed.MARKS`: the count of presets put in
  force, the fan curves read or written, the cooling, the power source, the
  gate);
- what the hardware holds, its drift or the health checks differ from the
  last look, every 10 s (`system`).

`hydroc/server/broadcast.py` keeps the open streams and the one task that
samples for them, at the interval picked in Settings, only while one is
open. The machine is read once for all of them. Each listener has a queue
of 32 and loses its oldest events if it falls behind. A stop ends the
streams first (`DaemonServer`), so the server doesn't wait out its grace
period for them. The readings and figures are composed once
(`hydroc/server/feed.py`), for their GETs and the stream alike.

The page reads the stream with the generated client and fans it out
(`web/src/lib/stream.svelte.ts`, `dispatch.ts`). The tray and the window
read it with libsoup 3 on their GLib loop (`desktop/stream/`). The DMS
widget reads it through `curl` in a Quickshell `Process`.

**Where it's kept.** `hydroc/storage/` is how the app keeps things, apart
from what it keeps. A `Store` hands out `Section`s by name; a section is a
set of keys with JSON values, read whole and changed by `update(change)`:
the change gets what is kept and returns what to keep, with nothing else
writing in between (`base.py`). Behind them: SQLite (`sqlite.py`), a JSON
file (`jsonfile.py`: a command's `--profile`) and memory (tests). Each concept has its own class or functions
over a section and doesn't know which it has: the profile
(`core/profile_store.py`), the dock's state (`lpp/state.py`), the firmware
the owner accepted (`core/gate.py`), the boot capture (`core/found.py`),
the tray's figures (`desktop/tray/prefs.py`), the display's modes
(`display/daemon.py`).

| Store | File | Written by | Sections |
|---|---|---|---|
| the machine's | `/var/lib/hydroc/hydroc.db`, 0644 | the service, as root | profile, dock, accepted_firmware, found_at_boot |
| each user's | `$XDG_STATE_HOME/hydroc/user.db` (`~/.local/state`) | that user | tray, display |

One table, `entries(section, key, value)`, the value JSON; a change
writes only the keys that changed. A write is `BEGIN IMMEDIATE`, so two
processes changing one section take turns (a 5 s busy timeout). The
journal is SQLite's rollback journal, not WAL: a WAL reader writes the
`-shm` file beside the database, which a user can't in root's folder, and
users read the machine's file (the CLI's drift, locks, export) through a
read-only URI. The schema is `storage/schema.py`: ordered steps, the file's
`PRAGMA user_version` the number applied, the rest applied in the first
write's own transaction; a file from a newer version is refused, not
written. What a concept keeps has no upgrade step: it's read as it is, and
a key the code no longer knows is left alone. The files kept before the
store (`/etc/hydroc/profile.json`, `lpp.json`, `~/.config/hydroc`) aren't
read; `hydroc profile import` takes a profile in.

What stays a file: `/run/hydroc` (the EC lock, the token, the mark that
the settings were applied this boot, Power Saver's and the battery
lighting's state, all for this boot only), the panel's colour profiles in
`/var/lib/hydroc/icc/`, the desktop's palette in `~/.config/hydroc`, and
the page's layout in the browser's localStorage.

They were separate units until 2026-12-16 (`hydroc-apply`, `hydroc-resume`, `hydroc-lpp`).
The split bought nothing the packages don't already give, and cost a second owner of
the hardware at boot and on resume: the oneshots wrote the EC while the server might
be writing it too. In one process, apply and the subscribers take turns on the hub's
worker and share one EC lock.

**Where things live.** `hydroc/` is the engine, one subpackage per thing a
user can control: `performance` (the machine's modes, presets, the profile
button), `fans` (fan curves and their profiles per cooling), `gpu`, `battery`,
`lighting`, `keyboard`, `display`, `lpp`; plus `core` (which machine, the
settings surface; the saved profile in `core/profile_store.py`), `security` and `support` (the doctor's
checks in `support/health.py`). `hydroc/cli/` and `hydroc/server/` stay at the top: they
serve every feature. The interfaces sit beside it, one language each:
`web/` (the page the daemon serves, and its TypeScript client in
`web/client/`) and `desktop/` (the window, `python -m desktop`; the tray
icon, `python -m desktop.tray`; the shell plugins in `desktop/plugins/`;
its Python client in `desktop/client/`; `desktop/consts_shell.py` holds
what the window and the tray share). `api/` is what both clients are made
from: the OpenAPI document and its generator (`make clients`). `install/` installs all of it, the units
in `install/systemd/` included. `hardware.py` still holds every feature's
settings; it splits into the subpackages once the retired machines' code is gone.

**Which machine it is.** `hydroc/core/machine.py` asks `vendors/` once
(`loader.detect()`: DMI, the CPU and GPU, and the EC project ID against
`config/`) and keeps
the machine's class. The engine asks it for capabilities, never for a model
or a register; the class writes only the registers its data marks `rw`, by
name. The engine's own `EC` object writes nothing. See
[`docs/declarative-vendors.md`](declarative-vendors.md).

**Design rules:**

1. **Read hardware state at startup, then reconcile.** Settings evaporate (§5),
   so a UI that trusts its stored preference will confidently show the wrong
   thing. Read first, show the truth, then re-apply.
2. **Prefer driver sysfs over raw EC access.** Use `charge_types`, hwmon and the
   platform attributes wherever they exist. Reserve `ECRR`/`ECRW` for what has
   no driver path, and only through the machine's class.
3. **The profile file is intent; the hardware is state.** Keep them separate and
   surface drift rather than hiding it.
   - CPU power, GPU power, the fan curves and the CPU's frequency range are
     each the system's until the user takes them over (`hardware.GROUPS`):
     `cpu_power_system`, `gpu_power_system`, `fan_curve_system`,
     `cpu_freq_system`. The UI's switch for each reads the other way round:
     on overrides the system.
   - While a group's switch is on, nothing in it is written or reported as
     drift, so other software can drive it.
   - It's released back to the firmware once, by the request that switches it
     on, and never by a boot, a resume or Re-apply.
   - The user's values sit on top of whichever mode is in force, and are
     written again after every mode change.
   - A preset (`hydroc/performance/presets.py`) is a mode plus CPU power,
     GPU power and the CPU's frequency range (`presets.SETTINGS`), each its
     own or the system's. The built-in presets are the
     machine's modes: they leave the rest to the system, but a mode in
     `config/` may give its built-in CPU limits of its own (core.yaml's
     mode `cpu_power`, checked against the variant's `cpu_power` by the
     loader), and then those are written with the mode. On the G2, Office
     holds 45/45 W, Balanced 85/85 W and Beast 145/160 W (sustained/short),
     what each mode's firmware does on its own (measured 2026-12-15).
     A built-in can't be changed, so the page shows its switches read-only.
     The user's presets live in the profile under `presets`.
   - Each mode is a category: its built-in preset, which can't be changed,
     and the user's made from it (a preset never changes mode). One preset
     per mode is active, the built-in until another is chosen, kept in the
     profile under `preset_active`. Active is not applied: it is what the
     mode stands for, what the profile button puts in force when it reaches
     that mode. Applying a preset also makes it its mode's active one; the
     one last applied is under `preset`.
   - A user's preset has those settings once per cooling: air, and
     each kind a peripheral brings (the dock's cooling, from config). A
     preset is its mode, its id and the cooling in force. A preset's
     settings are stored under `cooling: {air: {...}, water: {...}}`; one
     saved before this has its settings flat, which count as air, and a
     missing cooling falls back to air. When the cooling changes
     (`hydroc/lpp/events.py`), the running preset's settings for the new
     cooling are put in force. If what's running matches no preset,
     nothing is applied. At start nothing is applied either, unless
     what's running is a preset's settings for another cooling.
   - A preset may be named for each power source, under
     `preset_on_power`: `ac` (the brick), `usbc` (a USB-C supply that
     powers the machine) and `battery`. A USB-C supply counts only while
     the battery isn't discharging; one that offers power the machine
     isn't taking (a dock giving too little) is battery
     (`hydroc/battery/supplies.py`). On a change of power source
     (`hydroc/battery/events.py`), the one named is put in force, in the
     cooling in force. None named, the change applies no preset, and the
     one running stays. Deleting a preset un-names it. The source last seen
     is kept in the profile (`power_source_seen`), so a change made while
     the service wasn't running (shut down plugged in, booted on battery) is
     followed at start, before the cooling is.
   - A mode the firmware won't take on a source is listed in config
     (`modes.<id>.refused_on`, as measured). A preset of it, or the mode
     itself, is refused there before anything is written, with why; it
     can't be named for that source, and the profile button passes it by.
     The app greys Apply and the menu entry, with the reason, and reads
     the source from `/api/telemetry` (`power_source`).
   - What `/api/telemetry` serves is read from two sources, each on its own
     interval (`hydroc/support/monitoring.py`): the EC (temperatures, fans,
     battery) and the kernel (CPU load, clock and package power, and the
     GPU's figures when asked). Each is a `Sampled` that reads again only
     once its last reading is 0.9 of an interval old, so many windows asking
     cost the hardware no more than one. The intervals are the profile's
     (`monitor_ec_ms`, `monitor_kernel_ms`), set by `POST /api/monitoring`
     within the bounds of `config/app.yaml`; a saved one outside them, after
     the bounds move, is the default. The event stream (`/api/events`)
     sends the readings at the faster interval, so the pace is the daemon's.
   - The figures shown, in the window's Statistics pane and the tray's
     tooltip, are defined once (`hydroc/support/stats.py`): each reads keys
     of the telemetry, and of the dock's status, and is served as text by
     `GET /api/stats?items=…` and on the event stream (`?stats=…`), with the
     count of presets put in force. The GPU is asked only for the GPU's figures,
     the dock only for its own. `GET /api/stats/catalog` lists them.
   - The battery's charge and rate between the EC's reports
     (`hydroc/battery/estimate.py`): the EC can report the charge in
     coarse steps minutes apart, so each step is a sample of the rate (the
     step over the time since the last) and their EMA carries the charge
     forward, within a step of what the EC says. How many it averages
     over is picked on the Battery page (Charge Estimation Samples,
     `charge_ema_samples` in the profile, `POST /api/charge-estimate`)
     within `battery_estimate.ema_samples` (`config/app.yaml`); a change
     keeps the average so far. The first step
     seen starts no sample (when it happened is unknown); a turn from
     charging to draining starts again, from the EC's own current.
   - Every preset put in force is logged with the one it replaces and its
     cause: chosen in the app or from the tray, the profile button, a power or cooling
     change, and what told the service of it (`preset fast -> user-cool
     (air): power ac -> battery (kernel: change ADP1, change BAT0)`).
   - Putting a preset in force goes through the same apply as everything
     else, against the profile it replaces. So whatever the preset leaves
     to the system is released.
   - A preset may run tools for the CPU and for the GPU, up to 8 each, in
     order (`hydroc/performance/tools.py`): other programs, for what the
     app has no control of. Only those `config/app.yaml` lists for that part
     can be run (`supported_tools`: a name, the paths it may be at, and the
     arguments that always come first); a preset names each and gives the
     rest of its arguments. They are settings like the others (`gpu_tools`,
     a list of `{name, args}`, with `gpu_tools_system` True for none), run as root by
     the apply after the mode, which may reset what they set, and before the
     groups, so the app's own settings have the last word. They run each
     time they're applied: a preset put in force, at boot and on waking, but
     not on a bare mode change. Nothing reads them back, so they are never
     drift; one that fails, or runs past 60 s, is a failed change and the
     rest go on. It stays in the profile all the same, to run again. How
     each last went is kept in memory (`ToolRuns`); what a failed one
     printed is served only by `/api/tools/runs`, a GET that needs the token
     (`hydroc/server/guard.py`), as it's a root program's output. The
     change's error, which an apply's status shows openly, is just the exit
     status.
   - What cools is part of a preset. Each cooling's settings name a fan
     profile of that cooling (`fan_profile`) and, in a dock's cooling, a
     dock profile (`dock_profile`); either left out is the system's, and a
     built-in leaves both to the system. Putting the preset in force writes
     the fan profile's curves in the same apply as its mode and power, then
     sends the dock profile to the dock's link (`hydroc/lpp/profile_service.py`).
     So when the cooling changes, the fans and the dock follow with the
     preset; nothing else moves them. Which fan and dock profile is in
     force (`fan_profile`, `dock_profile` at the top of the profile) counts
     in telling which preset is running. Fan boost is carried across.
   - Fan profiles (`hydroc/fans/profiles.py`, under
     `fan_profiles_by_cooling: {air: {name: curves}, water: {...}}`) are a
     cooling's own: one for water is made, changed and named apart from
     air's, and the same name may be used in each. The machine's own
     curves are offered in every cooling. Dock profiles
     (`hydroc/lpp/profiles.py`, under `dock_profiles`) are a fan curve and a
     pump curve each, either the system's; `System` is the dock's own. The
     profiles' packages know nothing of presets: `hydroc/performance/cooling.py`
     renames a profile in the presets that name it, and a profile a preset
     names can't be deleted. Saving the profile in force writes it at once
     (the fans' curves, or the dock's); nothing else on those pages writes.
     On the Fans page `System` is listed first, as the dock's is: picked
     when the fans are the system's, its charts are read-only and draw no
     curve, as the firmware doesn't say what it follows (the fan tables hold
     only what's written, and the curves `/api/fan` reports while the fans
     are the system's are the saved ones, to edit), only where it has the
     fans while it does. Every profile can be picked and changed whatever
     is in force.
4. **One owner per device.** Two processes writing the chin bar produced the
   original intermittency. The daemon owns the hardware, and clients talk only to
   the daemon.
5. **Told, not polling.** What the daemon reacts to arrives as an event.
   - Each package with something to react to has an `events.py` holding a
     `Watch` (`hydroc/core/events.py`). A Watch is one piece of state, how to
     read it, and which kernel subsystems' uevents can mean it changed. For
     example, `hydroc/battery/events.py` watches mains, USB-C or battery
     through the `power_supply` class.
   - One hub per process reads the kernel's uevent netlink socket (group 1:
     the kernel's own messages, the same on every distribution, with or
     without udev). It also watches logind's `PrepareForSleep` through
     `gdbus monitor` for waking.
   - A message is a trigger, never the answer. The Watch re-reads the
     state the documented way and tells its subscribers only if it changed,
     so no device name or driver detail is relied on.
   - A burst of messages is read once, after it settles. Subscribers run in
     order on one worker thread.
   - Each read carries its cause into the change it finds
     (`Transition.cause`): the burst's uevents, "on waking", "at start". A
     change is logged with it, as are going to sleep and waking; each uevent
     a Watch wants, and a read that found nothing changed, only at debug
     (`--verbose`), since a battery sends one every few percent.
   - The one timer left is Power Saver's re-assert while it is engaged.
     What it guards against (a Wi-Fi reconnect resetting power save)
     announces nothing.
   - The clients are told the same way: by the daemon's event stream
     (`/api/events`, section 6), not by asking again on a timer. The
     daemon's own sampling for it, and its look at what the hardware holds
     every 10 s, run only while a client is listening.

### Privilege model

Every EC access, hidraw open and libusb claim needs root, and a GUI must not run
as root. So the daemon is the only root process the user talks to. GET requests
are open. Every POST says its body is JSON (a form a page elsewhere posts is
not), and carries a token from `/run/hydroc/token` (mode 0400), owned
by the active seat0 user as logind reports it, and reissued when that user
changes (`hydroc/security/apitoken.py`). A client that cannot read the token gets a
read-only app. `acpi_call` is root-only by nature, which is another reason EC
access stays in the daemon.

A preset's CPU and GPU tools (`hydroc/performance/tools.py`) are other
programs the daemon runs as root, so the token can choose what root runs,
within limits nothing it reaches can widen:

- only the programs `config/app.yaml` lists, installed with the app and
  root's; a preset names one, never a path;
- only from a file that it, what it links to, and every directory above
  either, are owned by root and writable by no one else: a program anyone
  else could replace isn't run;
- with the listed arguments first, then the preset's, split as a shell
  would but never given to one, so `;`, `|` and `$(…)` are only text.

What's left is what the listed program does with any arguments. That is
the list's to judge: a program's subcommand that runs others, or writes
files it's told to, doesn't belong in it, or its fixed arguments must rule
it out (LACT's `cli`, never its `daemon`). Each run is logged with the
command, its exit status and the last lines it printed.

Before any of that writes, the firmware gate (`hydroc/core/gate.py`) must be
open: the machine supported, and its firmware measured or accepted by the
owner. Until then the services don't start and POSTs get 423. The states and
the owner's three answers are in docs/declarative-vendors.md, "The startup
gate".

What root runs is root's too. The installer deploys the checkout to
`/opt/hydrocontrol` (`install/deploy.py`): git's tracked files, copied as root
0644/0755, no symlinks, staged beside the old copy and swapped in by a rename,
with a `build.json` stamp since `/opt` has no git to ask. Every unit, the
launcher and the shell plugins point there. The checkout is read through one
handle opened from `/` without following a symlink, each file with
`O_NOFOLLOW`, and a file its owner doesn't own is refused, so the checkout's
owner can't steer root into copying something else into a world-readable tree;
git runs as that owner, since a repository's config can name commands. The
window's Repair goes through pkexec only to a tree that is root's alone
(`privileged_root()`), which the deployed copy is. From upstream f927ac1.

---

## 7. Open questions

The LPP dock's open questions are in §3.5 and the chin bar's in §3.3. A
machine's own open questions live with it: its brand README, or its
`tools/diagnostics/<machine>/` notes. On a new machine, each feature is
unlocked in the same order: measure it, run one reversible write test, then add
the variant entry.

---

## 8. Where this is going

[`docs/declarative-vendors.md`](declarative-vendors.md): each machine
described as data in `config/` with an enforced schema, one class per variant in
`vendors/`, and code for retired machines removed rather than ported.

The list that used to be here is closed:
- The fan-curve feature shipped.
- The LPP items are in §3.5.
- envycontrol integration was dropped, because it changes which GPU renders, not
  how the hardware is routed.
- The Rust/Tauri port is not part of the current plan.

---

## Credits

Much of this came from reading published work before probing. Each source is
credited where it is used:

- **tuxedo-drivers** (TUXEDO Computers): the TDP latch, the chin bar protocol
  (`ite_8291_lb.c`) and the charging-profile mapping. The kernel
  platform driver we build with `patches/` for the Uniwill chassis derives
  from it.
- **OpenRGB** MR 3166: the ITE 8233 chin bar packets (§3.3).
- **[LibreLPP](https://github.com/Sebastian-Alexis/LibreLPP)** (MIT, Copyright
  (c) 2024 sra): the LPP dock's frames, UUIDs and pump encoding (§3.5).
- **MechControl-RE**: the NVIDIA mux table in SSDT13 (FINDINGS.md §7.7).

A Windows install was never needed. The Windows app's files have repeatedly been
useful. Read them with `strings -el`, because .NET stores UTF-16 and an ASCII
scan finds nothing.
