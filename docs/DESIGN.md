# HydroControl — design

**Scope:** Linux control for Eluktronics laptops on the Uniwill (Tongfang)
chassis. The project started on the HYDROC-16 G1 (Intel). It is developed on
the HYDROC-16 G2 (AMD) now.

**What lives where:**

| | |
|---|---|
| this file | the rules for the whole chassis: access paths, the devices beyond the EC, corrections, the volatility model, and how the application is put together |
| [`docs/declarative-vendors.md`](declarative-vendors.md) | where the architecture is going: each machine described as data in `config/`, with one class per variant in `vendors/` |
| `config/` | what each register means on each machine, with a description on every field |
| [`tools/diagnostics/hydroc16_g1/FINDINGS.md`](../tools/diagnostics/hydroc16_g1/FINDINGS.md) | the G1's register-level findings, under their old numbers here: §3.1 power limits, §3.2 battery, §3.6 fans, §3.7 performance modes, §7 open questions |

**Which machine.** Most of what follows was measured on the G1. Anything
measured on the G2 says so. Everything else is a lead on the G2, not a fact.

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
| Fans & temps | hwmon whose `name` reads `uniwill` |
| Platform toggles | `INOU0000:00` — ACPI-derived, stable |

**Almost nothing persists.** The EC keeps charging profile, the custom-profile latch, and
CPU power limits in volatile state that clears on every power cycle. This is not a
detail — it is the reason the application must be a daemon rather than a settings panel.
See §5.

---

## 2. Access layers

Five independent paths reach this hardware. They do not overlap.

| Layer | Reaches | Mechanism |
|---|---|---|
| `uniwill-laptop` sysfs | platform toggles, hwmon, battery | the stock driver, built by DKMS with this machine's entry from `patches/` |
| ACPI `ECRR`/`ECRW` | the entire EC address space | `acpi_call`, MMIO (G1 `0xFE410000`, G2 `0xFED50000`) |
| UEFI variables | the GPU mode | efivarfs; applied by the BIOS at the next boot (`hydroc/gpumode.py`) |
| hidraw feature reports | chin bar | `HIDIOCSFEATURE(9)`, 8-byte packets |
| libusb | keyboard RGB | `ite8291r3` |

### The EC has two windows, both via ECRR/ECRW

The DSDT wraps the EC as memory-mapped I/O and serialises access behind the ACPI mutex
`UWOL`:

```
Method (ECRR, 1) { Local0 = (0xFE410000 + Arg0); Return (MMRW(Local0, 0, 0, 0)) }
Method (ECRW, 2) { Local0 = (0xFE410000 + Arg0); MMRW(Local0, 1, 0, Arg1) }
```

- **`0x07xx` — the settings window.** What the `uniwill-laptop` driver knows about. This
  is the **write** side.
- **`0x04xx` — the ECXP window** (`SystemMemory` at `ECMA + 0x400`, same base). The EC's
  **live** values. Writes here are accepted by `ECRW` and silently discarded.

That is the G1's DSDT. The G2's is identical apart from the base, `0xFED50000`,
and the code only ever calls `ECRR`/`ECRW`, so the base never matters.

Going through `ECRR`/`ECRW` is materially safer than `/dev/mem`, which would bypass the
`UWOL` lock and can race the EC's own firmware.

**`ECRW` validates nothing.** It is a debugging tool. The application must never call it
directly for anything with a driver-backed sysfs path. Every write goes through
`hydroc/ec.py`, which refuses an address the identified model does not allow.

---

## 3. Feature surface — the devices beyond the EC

§3.1 (CPU power limits), §3.2 (battery), §3.6 (fans) and §3.7 (performance
modes) were findings about the G1's EC. They are in
[`FINDINGS.md`](../tools/diagnostics/hydroc16_g1/FINDINGS.md) under the same
numbers. Which capabilities each machine has is its class's in `vendors/`,
with its data in `config/` ([`declarative-vendors.md`](declarative-vendors.md)).

The chin bar and keyboard controllers below are the same parts on the G2: `lsusb` shows `048d:7001` and `048d:600b` there too.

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

Control Center's effect set is `[1, 2, 3, 5, 9, 13, 32]` from `RGBKeyboard.reg`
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
| Pump mode | `FE 1C 01 3C <mode> 00 00 EF` |
| Init, purpose unknown | `FE 1E 01 00 B8 FF 00 EF` |
| Status / keepalive | `FE 33 00 00 00 00 00 EF` |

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

**Architecture: a sidecar, not part of the HTTP daemon.** `hydroc.lppd` owns the BLE
link and exposes a Unix socket at `/run/hydroc/lpp.sock`; `hydroc.server` proxies
`/api/lpp/*` to it. Three reasons: `bleak` is async and the HTTP bridge is a synchronous
threaded server holding the EC lock; the dock is optional hardware and `bleak` should not
become a hard import for a machine that will never have one; and one owner per device —
the same rule the chin bar follows. If the sidecar is not running the UI hides the
section, and nothing else degrades.

**Verified 2026-08-26** against a real dock: scan, connect, init, and fan control
confirmed *audibly* via `POST /api/lpp/set` with `bleak` 3.0.2.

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

Two operational notes. `bleak` must be importable **by root**: the sidecar runs
under systemd, so a `--user` install is invisible to it (DESIGN.md §4.4). And
`Dock._load_state` accepts LibreLPP's own `state.json` verbatim — its `pump` is
a raw device code, which the "older file" compatibility path already handles —
so migrating a user's existing settings is a file copy.

**The trailing `sw` goes exactly once.** LibreLPP sends `init_cmds` (four framed
commands plus `sw`), then `init_cmds[:-1]` -- the four frames again, *without*
`sw`. We sent it on both passes. `sw` reads as *switch*, so a second one may
toggle the dock back out of the mode the first selected. Untested either way;
the asymmetry is reproduced because it is in the reference, not because we have
shown it matters.

**Still unknown:** what the dock sends back on the RX characteristic — but it is
worth decoding, and Control Center says so. `GamingCenter3_Cross.dll` (UTF-16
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
after the sidecar exits for any reason, a plain BLE scan can never find the dock
again. It looks exactly like the dock being powered off, and the obvious remedy
-- power cycle it -- works, which is how the real cause stayed hidden.

`BleakClient.connect()` does not help either: bleak needs the device present in
BlueZ's discovered-object tree and reports `Device ... was not found` for a
cached-but-silent peripheral. **`bluetoothctl connect <addr>` does**, because
BlueZ opens a *directed* connection from its own cache. Once BlueZ holds the
link, bleak attaches to it normally.

So the connect order is: `HYDROC_LPP_MAC` -> the remembered address -> whatever
BlueZ already knows -> a scan -> **a directed BlueZ connect, then attach again**.
Without that last step every sidecar restart, every reboot and every update
needed a physical power cycle of the dock.

Related: a cached address is not a reachable device. `bluetoothctl devices`
keeps entries long after the peripheral has gone silent, so "BlueZ knows it"
must never be read as "we can connect to it".

**Credit.** The frame layout, service UUIDs and pump encoding were established by
[LibreLPP](https://github.com/Sebastian-Alexis/LibreLPP) (MIT, Copyright (c) 2024 sra),
which reverse-engineered them from the Windows Control Center. `hydroc/lpp.py` is an
independent implementation against those facts, not a copy of that code, but the
knowledge is theirs and this project would not otherwise have had it.

**The RX channel is mixed.** ASCII (`sw` → `"MCU F/W Version: 2.0.0.4"`) is
interleaved with framed replies (`FE 31 05 02 EF`, opcode `0x31`, payload
`0x05`, unexplained), and notifications can arrive **fragmented**. Any parser
must reassemble on `FE`…`EF`. Next: decode the `0x31` frame from the captured
notifications, then probe the ASCII console (`?`, `help`) carefully, because it
drives a pump.

**LPP RGB.** It is unknown whether the dock has addressable lighting at all. The
only lead is the init frame `FE 1E 01 00 B8 FF 00 EF`, where `00 B8 FF` reads
like an RGB triple.

---

### 3.8 Thermals, fans, platform toggles ✅ read/partial

Measured on the G1.

hwmon (`name` = `uniwill`): `temp1_input` CPU, `temp2_input` GPU (m°C), `fan1_input` /
`fan2_input` RPM, `pwm1` / `pwm2` 0–255 **read-only**.

`/sys/bus/platform/devices/INOU0000:00/`: `fn_lock`, `super_key_enable`,
`touchpad_toggle_enable`, `ac_auto_boot`, `usb_powershare_high` (all 0/1), and
`ctgp_offset` (GPU configurable TGP offset in watts).

**UI constraint:** `ac_auto_boot` and `usb_powershare_high` are mutually exclusive — the
driver rejects both on. Present as a three-way choice, not two independent switches.

---

### 3.9 Power Saver ✅ verified on hardware — Linux-only, not from Control Center

Measured on the G1, under CachyOS; the levers are generic Linux ones.

`power_saver: auto | on | off` (default `auto`): on unplug, a bundle of levers chosen
by measurement; on plug-in, everything given back. `hydroc/powersaver.py`, driven by
hydroc-server's power watcher.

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
read every 2 s — which, unlike `nvidia-smi`, never wakes it — and the UI says when
it is awake on battery and which processes hold it. ~29 W was seen with it at P0.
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

## 4. Corrections — do not re-tread these

Each of these was investigated and closed. They are recorded so nobody repeats them.
All were measured on the G1 unless marked. On the G2 they are strong leads, not facts.

| Path | Verdict |
|---|---|
| **EC lightbar registers** (`0x0748`–`0x074B` AC, `0x07E2`–`0x07E5` BAT) | **Inert on this model.** Writes are accepted and read back correctly but drive nothing. Setting `APP_EXISTS`, clearing `WELCOME`/`S0_OFF`, and writing RGB produced no visible change while the ITE 8233 kept cycling. `UNIWILL_FEATURE_LIGHTBAR` was removed from the device descriptor, so `uniwill:multicolor:status`, `rainbow_animation`, and `breathing_in_suspend` no longer appear. Drive the bar over hidraw only. |
| **64-byte HID output report** on the 8233 | Declared in the report descriptor and accepts writes (10 framings tried, all 65 bytes accepted), but produces no effect. Not the colour channel. |
| **`0x16` effect-selector family** | Wrong family — that is the ITE **8291 keyboard's** effect selector. The 8233 uses `08 22`. A 142-candidate sweep of `0x16` found nothing. |
| **Writing `0x046A`/`0x046B`** to set power limits | Accepted by `ECRW`, silently discarded. That window is the live readback. Write `0x0783`/`0x0784`. |
| **WMI mailbox as a special latch** | `WKBC`/`RKBC`/`SCMD` are a generic EC read/write channel (`FUNCTION_WRITE=0`, `READ=1`, `FEATURE_TOGGLE=5`). tuxedo-drivers sets the charging profile with a plain `0x07A6` read-modify-write, exactly as we do. There is no magic commit command. |
| **FIXCGLM overlay premise** ("ECRW→MMRW writes to CGLM are silently ignored") | **Disproven on this EC** (2026-08-27, `tools/charge_path_probe.py`, artifact saved). Plain ECRW writes to `0x07B9` and `0x07A6` land and hold for hours — and a discriminating re-test showed **WKBC writes `0x07B9` too**, so the premise fails in both directions. The overlay was never loaded here (stock SSDT12 is 14.8 KB; FIXCGLM is 338 bytes) and **`SCHG` exists in no DSDT on this machine**, so the reference driver's SCHG routing is dead without it. Its "shadow set" is not a set to write: `0x0497` and `0x04AB` are in the `0x04xx` live window and cannot be written, `0x087F` rejects writes, and `0x07CD` is the overlay's own GCHG scratch slot. See [`FINDINGS.md`](../tools/diagnostics/hydroc16_g1/FINDINGS.md) §3.2. |
| **`WQBA` WMI MOF** | Decodes to Microsoft's stock `AcpiTest_*` sample template (GUIDs `ABBC0F60`–`ABBC0F72`). `GetSetULong` is the generic pipe; no semantics. Command meanings live in `GamingCenter3_Cross.dll`. |
| **`ec_sys` / `/sys/kernel/debug/ec/ec0/io`** | The true EmbeddedControl region (`ECMP`) holds only `XSEC` at 0x40 and `DEVS` at 0x7B. Everything interesting is in the MMIO windows. |

**Process note:** the chin bar protocol and the TDP latch both came from published
drivers (`ite_8291_lb.c`, tuxedo-drivers) after extended blind probing. **Check prior art
before probing.**

---

### 4.1 `0x0741` bit 0 is the master switch, and it sits above the TDP latch

Settings stopped taking effect: power limits accepted, then reverting to `0`, the
EC running its own 75/75/250 defaults. The custom-profile latch (`0x0727` bit 6)
read **armed** throughout, so the obvious suspect was innocent.

The real gate is one the project had never looked at. From `uniwill-acpi.c`:

```c
#define EC_ADDR_AP_OEM      0x0741
#define ENABLE_MANUAL_CTRL  BIT(0)

static int uniwill_ec_init(struct uniwill_data *data)
    regmap_set_bits(data->regmap, EC_ADDR_AP_OEM, ENABLE_MANUAL_CTRL);
    devm_add_action_or_reset(data->dev, uniwill_disable_manual_control, data);
```

The driver **sets** it at probe and **clears** it from a devm cleanup action when
the module unloads. It is the EC's "host software is in control" switch, and it
sits *above* the custom-profile latch:

| `0x0741` b0 | `0x0727` b6 | Result |
|---|---|---|
| set | set | power limits apply |
| set | clear | writes accepted, silently discarded (documented, expected) |
| **clear** | **set** | **writes accepted, latch reads armed, EC ignores everything** |

That third row is the trap. Every indicator this project had said healthy.

**Anything that unloads the module clears it** -- `make install` or `make repair`, a DKMS
rebuild, a manual `modprobe -r`. If the module comes back, `uniwill_ec_init()`
sets it again; if the reload is incomplete, the machine looks fine and silently
ignores the application. Reloading the driver is the fix, and it is now offered
as a `Repair` action rather than left to be rediscovered.

**Why `write_verify` did not catch it.** It writes, waits 50 ms, reads back. The
EC accepted the value into the register and zeroed it later on its own schedule,
so the readback passed. `write_verify` proves a register *took* a value; it
cannot prove the value *survived*, and nothing in this codebase re-checks after
the fact. Drift detection is the thing that would have caught it, and it did --
it reported the mismatch correctly the whole time. The report was read as a bug
in drift rather than as drift doing its job.

**Confidence.** The reload fixed it and the driver source makes the mechanism
plain, but no snapshot was taken before the reload, so this is a strongly
supported inference rather than a demonstrated one. `tools/ec_state_capture.py` exists
to make the next occurrence provable instead of argued.

**On the G2 too (measured 2026-12-15).** With the module unloaded and bit 0
clear, the firmware cycles its own performance modes when the button is pressed
(`0x0751` `0x10` → `0x00` → `0xA0` → `0x30`). With the module loaded and bit 0
set, the button only raises `KEY_F14` and the EC changes nothing. So on both
machines the bit means "the host is in control".

---

### 4.1b Sustained re-writes to the charge registers latched a bad state

**Recorded 2026-09-28 from the owner's account of earlier work, predating most
of this document. It is the only destructive result this project has produced,
and it was nearly repeated in ignorance.**

While exploring an 80% charge limit, an earlier session held the charge
registers by re-writing them continuously rather than setting them once. What
followed, in order:

1. **Charging started and stopped repeatedly.** Bang-bang, no deadband: stop at
   the threshold, capacity sags, resume, stop again.
2. A state where **the OS reported 100%** with the true charge unknown.
3. That state **survived reboots**. A reflash of the EC firmware cleared it.

Two conclusions, pulling in opposite directions.

**The machinery is not inert.** Step 1 is a percentage ceiling engaging. Every
measurement since -- three write doors, a full cycle under Stationary, 981
samples with `CHARGE_CTRL_REACHED` never arming -- has been taken with a single
write, and concluded that nothing responds. Something responded here. Whatever
separates the two cases is the thing this investigation has been looking for,
and "the code never runs" cannot be the whole story.

**And it is the one operation known to break this machine.** Everything else
here lives in volatile EC RAM where the backstop is removing power. This
latched.

**The recovery was probably cheaper than a reflash, and this was never tested.**
EC RAM survives a warm reboot, and on a laptop it survives soft power-off too,
because the EC stays alive on battery standby. Only removing power entirely --
AC out, battery disconnected, or a forced EC reset -- actually clears it. A
reflash works because flashing power-cycles the EC, not because the firmware
was damaged. **If this state is ever hit again, try full power removal before
reflashing.**

**It may also explain the outside report.** The "phantom full charge" described
elsewhere -- reported 100%, current reading zero or wrong, true charge
unknowable -- is the same symptom as step 2, and that report was also produced
by a sustained write loop, theirs to `0x35`. An induced fault state that looks
like a designed disguise is a simpler explanation than an ODM building an
elaborate deception, and it fits both accounts.

**Consequence for the probes.** `tools/diagnostics/hydroc16_g1/charge_profile_probe.py` writes the profile
once and `--drift-confirm` suppresses re-writes. That guard was added after a
spurious re-write cleared a latched ceiling; it now has a second and better
justification. A `--keepalive` mode was proposed and **withdrawn** on this
evidence. The same question is answerable from Windows by watching what the
Control Center service does, at no risk, and that is where it should be
answered first.

It also limits what the footprint capture can conclude. A flat `0x0742` bit 2
across a single-write run shows the code does not run *under those conditions*.
It cannot show the code never runs, because we have an account of it running.

### 4.2 The EC needs 6 ms between accesses, and starving it stops the fans

**Reading EC registers too fast stops the fans.** Not writing — reading.
`tools/diagnostics/hydroc16_g1/fan_recover.py --report` performs ten reads and no writes, and the fans dropped to
0 rpm. They came back on their own a few minutes later with no power cycle, which is
the tell: this is a **transient starvation, not a latched state**.

**Correction to the first diagnosis.** This was originally written up as general
read-rate starvation. That does not survive contact with the evidence: `hydroc.server`
does ~11 EC reads per `/api/state` poll, every 10 s for a full working day, with no fan
trouble at all -- more reads than `fan_recover --report` performs once. Volume is not
the discriminator. The one thing `--report` did that nothing else in the project does is
read **`0x0464`/`0x0465`/`0x046C`/`0x046D` -- the fan tachometer registers -- through
`ECRR`. Reading the EC's own fan-measurement registers out from under it fits the
symptom far better. Those reads are now opt-in behind `--ec-tacho`; hwmon reports the
same values through the driver's path and is safe.

The 6 ms delay below is still correct and still applied -- the driver does it, the OEM
software does it, and adding it did make `--report` safe. But it was presented as *the*
cause with more confidence than the evidence supported.

`uniwill-acpi.c` says:

```c
/*
 * The OEM software always sleeps up to 6 ms after reading/writing EC
 * registers, so we emulate this behaviour for maximum compatibility.
 */
#define UNIWILL_EC_DELAY_US	6000
```

and calls `usleep_range(6000, 12000)` after **every** `ECRR` and `ECRW`. `hydroc/ec.py`
had no delay on reads at all. The EC services ACPI calls on the same firmware loop that
runs fan control; back-to-back reads starve that loop and the fans stop until the
traffic does. `EC._call` now enforces a 6 ms class-level minimum gap.

**This retroactively explains several earlier results, all of which were misread:**

| Symptom | Was blamed on | Actually |
|---|---|---|
| `0x07A5` write rejections that would not reproduce | EC-busy races | EC busy **because of us** |
| `fan_characterise.py`: 0 rpm at every duty | fans not responding | fans stalled by the sampling |
| Same run: `EC OVERRIDE` on every sample | EC thermal protection | our own polling of `0x075B` |
| Occasional garbled replies | firmware flakiness | probably the same cause |

The fan characterisation ran ~15 minutes at 60 W sustained with the fans stalled. It was
survivable only because an LPP and an external cooler were attached. **Note what that
implies about the backstop:** if the EC's fan loop is starved, so is whatever emergency
ramp lives on it. The real protection in that scenario was the CPU's own PROCHOT/Tjmax
throttling, which is independent of the EC — not anything we or the EC were doing.

Cost of the fix where it matters: `read_state()` ~0.07 s, a telemetry poll ~0.02 s. The
daemon's steady-state EC duty cycle is well under 1 %. **Bulk scans are the hazard** —
512 reads is 3 s of continuous EC traffic and a full `0x000`–`0xFFF` dump is 25 s. Pace
those harder than the 6 ms minimum, and do not run them under load.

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
(now `hydroc/ite.py`) found it by searching `$HOME` and `~$SUDO_USER` — which works under `sudo`, and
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

Measured on the G1. On the G2, the performance mode (`0x0751`) is back at `0x10`
after every boot, so it is volatile too. The rest has not been measured there.

| Setting | Storage | Survives power cycle? |
|---|---|---|
| Keyboard effect / per-key | 8291 onboard flash (`save=1`) | **Yes** — restored by the keyboard itself |
| Chin bar colour/effect | 8233 RAM | No — now saved in the profile and re-sent by `hydroc.cli apply` |
| LPP fan / pump | dock RAM | No — `hydroc-lpp` re-sends intent on every reconnect |
| Charging profile (`0x07A6`) | EC RAM | **No** — observed reverting to `HIGH_CAPACITY` after reboot |
| Custom-profile latch (`0x0727` bit 6) | EC RAM | No |
| CPU power limits (`0x0783`/`0x0784`) | EC RAM | No |
| Charge threshold (`0x07B9`) | EC RAM | Restored by the driver on resume; enforced below the ~4.175 V/cell ceiling, see [`FINDINGS.md`](../tools/diagnostics/hydroc16_g1/FINDINGS.md) §3.2 |
| Platform toggles (`INOU0000:00`) | EC | Believed yes — unverified |

This corrects an earlier assumption that the EC keeps its own persistent copy. It does
not, at least for the charging profile — the reboot on 2026-08-18 reverted it.

**Windows solves this with `UniwillService`**, a background service whose job is
re-applying EC settings at boot. That is not installer scaffolding; it is load-bearing,
and HydroControl needs the equivalent.

---

## 6. Application architecture

As built:

| Piece | Runs as | What it does |
|---|---|---|
| `hydroc-server` (`hydroc/server.py`) | root, systemd | The one process that touches the hardware: EC, hidraw, libusb and driver sysfs. Serves the UI (`hydroc/ui/index.html`) and a loopback API on `127.0.0.1:8781`. |
| `hydroc-apply`, `hydroc-resume` | root, oneshot | Re-apply the saved profile at boot and after resume (§5). |
| `hydroc-lpp` (`hydroc/lppd.py`) | root, systemd | Owns the LPP dock's BLE link, with a Unix socket at `/run/hydroc/lpp.sock` that the server proxies (§3.5). |
| `hydroc-display` (`hydroc/displayd.py`) | user unit | Holds Hyprland's colour matrix for the display modes. |
| desktop app (`hydroc/desktop.py`) | user | A GTK4 + WebKitGTK window on the same UI. Starts or repairs the daemon through pkexec. |
| `hydroc.cli` | either | status · state · telemetry · drift · apply · doctor |

**Which machine it is.** `hydroc/machine.py` asks `vendors/` once
(`loader.detect()`: DMI and the EC project ID against `config/`) and keeps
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
4. **One owner per device.** Two processes writing the chin bar produced the
   original intermittency. The daemon owns the hardware, and clients talk only to
   the daemon.

### Privilege model

Every EC access, hidraw open and libusb claim needs root, and a GUI must not run
as root. So the daemon is the only root process the user talks to. GET requests
are open. Every POST carries a token from `/run/hydroc/token` (mode 0400), owned
by the active seat0 user as logind reports it, and reissued when that user
changes (`hydroc/apitoken.py`). A client that cannot read the token gets a
read-only app. `acpi_call` is root-only by nature, which is another reason EC
access stays in the daemon.

---

## 7. Open questions

The G1's open questions are in
[`FINDINGS.md`](../tools/diagnostics/hydroc16_g1/FINDINGS.md) §7. The LPP dock's
are in §3.5 and the chin bar's in §3.3. On the G2, each feature is unlocked in
the same order: measure it, run one reversible write test, then add the variant
entry. Its open items are noted where that work happens.

---

## 8. Where this is going

[`docs/declarative-vendors.md`](declarative-vendors.md): each machine
described as data in `config/` with an enforced schema, one class per variant in
`vendors/`, and the G1's code removed rather than ported.

The list that used to be here is closed:
- The fan-curve feature shipped (FINDINGS.md §3.6).
- The LPP items are in §3.5.
- envycontrol integration was dropped, because it changes which GPU renders, not
  how the hardware is routed.
- The Rust/Tauri port is not part of the current plan.

---

## Credits

Much of this came from reading published work before probing. Each source is
credited where it is used:

- **tuxedo-drivers** (TUXEDO Computers): the TDP latch, the chin bar protocol
  (`ite_8291_lb.c`) and the charging-profile mapping. The kernel's
  `uniwill-laptop` driver, which we build with `patches/`, derives from it.
- **OpenRGB** MR 3166: the ITE 8233 chin bar packets (§3.3).
- **[LibreLPP](https://github.com/Sebastian-Alexis/LibreLPP)** (MIT, Copyright
  (c) 2024 sra): the LPP dock's frames, UUIDs and pump encoding (§3.5).
- **MechControl-RE**: the NVIDIA mux table in SSDT13 (FINDINGS.md §7.7).

A Windows install was never needed. The Windows app's files have repeatedly been
useful. Read them with `strings -el`, because .NET stores UTF-16 and an ASCII
scan finds nothing.
