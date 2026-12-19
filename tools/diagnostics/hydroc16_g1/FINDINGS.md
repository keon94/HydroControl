# HYDROC-16 G1: findings

The register-level findings from the HYDROC-16 G1 (i9-14900HX, RTX 4090, EC
firmware `117.ELUK`, project ID `0x19`). The project started on that machine.
These sections lived in the root `DESIGN.md` and `HANDOFF.md` until
2026-12-15, and moved here when the project turned to the G2. They are copied
verbatim, so "this machine" and "this EC" mean the G1 throughout.

**Section numbers are kept from `DESIGN.md`**, so an older citation such as
"DESIGN.md §3.2" or "§7.7" resolves here. Sections that are not about one machine
(chin bar, keyboard, LPP dock, toggles, Power Saver, the corrections in §4,
volatility) stayed in `DESIGN.md` under their old numbers.

## Read this before applying any of it to a G2

The G2 (Ryzen 9 9955HX3D, RTX 5090, project ID `0x1A`) uses the same EC family and
accessors, but it is a different machine. Measured on the G2 on 2026-12-15:

| | G1 (below) | G2 |
|---|---|---|
| `0x0751` | `MANUAL_FAN_CTRL` bitfield; bit 7 `FAN_MODE_USER` stops the fans and is one-way | the performance mode, written as a literal: `0x30` Beast, `0x20` Balanced, `0xA0` Office. In Office, bit 7 is set and the fans keep running |
| Performance modes | none in the firmware; the host decides (§3.7) | in the firmware; one `0x0751` write switches real CPU limits (145/85/45 W sustained) and the LED |
| `0x0727` bit 6 latch | clear at boot; armed means "Custom" | reads `0x40` at boot, so it is already armed |
| CPU power limits | EC `0x0783`–`0x0785`, with the PL4 half scale (below) | read 0 on the G2; the AMD limits sit behind the SMU |
| GPU mode | `UniWillVariable[0x62]` + `TpvSetup[0x01]`, values 1/2/4 (§7.7) | `OemMagicVariable[0x62]` behind `OemMagicDoor`, values 0/1; the BIOS offers only Hybrid and dGPU |
| dGPU only | the Intel iGPU leaves the PCI bus | the Radeon 610M stays on the bus; the panel moves to the NVIDIA GPU |
| `0x0786` | TCC offset | not TCC; never written |

The G2's register meanings live in `config/brands/eluktronics/hydroc-16.yaml`.
Treat any G1 finding as a hypothesis on the G2 until it has been measured there.

## From DESIGN.md

### 3.1 CPU power limits ✅ verified

Three steps, proven end to end: 75 W setting produced 75.0 W sustained package draw,
45 W produced 45.0 W (measured via the RAPL energy counter under
`stress-ng --cpu-method matrixprod`).

| Step | Register | Value |
|---|---|---|
| 1. Arm custom profile mode | `0x0727` bit 6 | set — the profile LED beside the power button turns **white**, matching Windows' custom-profile indication |
| 2. Write the limit | `0x0783` PL1_SETTING, `0x0784` PL2_SETTING | watts, directly; `0` = firmware default |
| 3. Confirm | `0x046A` PL1L, `0x046B` PL2L | live readback mirrors the setting |

Also present: `0x046F` PL4L = 125 W (peak), `0x046E` PL3L = 0, `0x0466` bit 0 = turbo.

**RAPL is not the source of truth.** `/sys/class/powercap/intel-rapl` reports 205 W
throughout regardless of the EC limit — the EC enforces outside the MSR path. A UI showing
"current power limit" must read the EC. Actual draw is only observable via the RAPL
*energy counter* under load.

Tooling: `tools/diagnostics/hydroc16_g1/tdp_latch.py --status | --enable | --disable | --set-pl1 <W>`, `tools/diagnostics/hydroc16_g1/powerwatch.py`.

### 3.2 Battery ✅ exposed, semantics partly open

Driver path: `/sys/class/power_supply/BAT0/`

| Attribute | Access | Values |
|---|---|---|
| `charge_types` | RW | `Trickle` · `Standard` · `Long_Life` (active one bracketed) |
| `charge_control_end_threshold` | RW | 1–100 |
| `current_now` | RO | µA — non-zero means genuinely charging; the hardest value to fake |
| `charge_now` / `charge_full_design` | RO | µAh; use design as the denominator for a true percentage |

EC registers: profile at `0x07A6` bits 5:4, threshold at `0x07B9` bits 0–6, and `0x078E` bit 3 —
which is `CHARGING_PROFILE`, not a charge-limit capability (set here, `0xFC`).

**Label mapping — confirmed** via the tuxedo-drivers comment (`0 => high capacity,
1 => balanced, 2 => stationary`), independent RE of the same EC:

| Control Center | EC value | Linux `charge_types` |
|---|---|---|
| Stationary | 2 | `Trickle` |
| Balanced | 1 | `Long_Life` |
| Long Haul | 0 | `Standard` |

**Unexplained:** neither `Trickle` nor `Long_Life` caps charging on this firmware. Both
charged to 6400 mAh at 4.21 V/cell with an honest coulomb count (delivered/reported ratio
1.00–1.07 throughout). tuxedo-drivers writes the identical register, so the write is
correct; the behaviour differs. Working hypothesis is a long-horizon hold-low policy
invisible to a single charge cycle. **Do not present these as percentage caps in the UI.**

**The threshold's "shadow set" is mostly unwritable — there is nothing to write.**
`tools/charge_path_probe.py` A/B-tested the two write paths live. The **2026-08-27 13:27**
run is the authoritative one: it writes a *different* value on each path (ECRW 85,
WKBC 75), so the two are distinguishable, and it saves a JSON artifact. An earlier run
wrote the same value on both paths and therefore could not tell them apart.

| Register | Window | Baseline | After ECRW 85 | After WKBC 75 | Verdict |
|---|---|---|---|---|---|
| `0x07B9` | `0x07xx` settings | 0x50 | **0x55** | **0x4B** | both paths write it |
| `0x07CD` | `0x07xx` settings | 0x5A | 0x5A | **0x4B** | WKBC writes it |
| `0x07A6` [5:4] | `0x07xx` settings | 0x20 | **0x10** | 0x10 | ECRW writes it; the WKBC step was non-discriminating |
| `0x0497` | **`0x04xx` live** | 0x45 | 0x45 | 0x45 *(wanted 0x65)* | **write rejected** |
| `0x04AB` | **`0x04xx` live** | 0x64 | 0x64 | 0xFF → **0x64** after 5 s | **EC overwrote it** |
| `0x087F` | outside both | 0xFF | 0xFF | 0xFF *(wanted 0x4B)* | **write rejected** |

Findings:

1. **The ECRW path is NOT dead.** `0x07B9` takes plain ECRW writes and holds them for
   hours across a working day. The FIXCGLM overlay's premise is **disproven** — [the chassis notes](../../../vendors/chassis/uniwill/README.md).
2. **WKBC writes `0x07B9` as well.** An earlier reading of this probe concluded the
   opposite, inferred from a restore that appeared not to take. That inference came
   from a test whose two paths wrote the *same* value and so could not distinguish
   them. With distinct values the answer is unambiguous: **both paths work.** Two
   samples were not a pattern — [the chassis notes](../../../vendors/chassis/uniwill/README.md) record the same lesson about `0x07A5`.
3. **The "shadow set" maps onto the two-window model of [the chassis notes](../../../vendors/chassis/uniwill/README.md), and most of it cannot be
   written at all.** `0x0497` and `0x04AB` are in the `0x04xx` live-readback window,
   which accepts writes and discards them: `0x0497` never moved, and `0x04AB` took
   `0xFF` and was restored to `0x64` by the EC within five seconds — visible only
   because the probe re-reads after settling, not at the immediate readback.
   `0x087F` sits outside both windows and rejects writes. Only `0x07CD` is writable.
4. **`0x07CD` is not a shadow of the threshold.** The overlay's own comment calls it
   "threshold register written by SCHG *for GCHG readback*", and its `SCHG` body says
   "Store requested limit in `0x07CD`". It is the overlay author's bookkeeping slot, so
   their getter could return their setter's argument; `GCHG` treats 0/0xFF as
   uninitialised. No upstream driver names it. The overlay has never run on this
   machine, so nothing has ever written it, and its value is unexplained EC data rather
   than a stale threshold. Reading "0x07CD=90 vs 0x07B9=85" as the set being *out of
   sync* compared two quantities never shown to be the same quantity.

**Consequence: "write the full SCHG set together" is retired as a fix direction.** It
would write two registers that cannot be written, one that sits outside both windows,
and one the overlay invented for its own readback. There is no shadow set to
synchronise.

**CORRECTED 2026-10-03: the threshold is enforced, below a voltage ceiling.**
Moved from 80 to 60 during a charge from 2%, charging stopped at 3.9348 V/cell
after 3054 mAh (reported 47%); raised back to 80, it restarted within one
30-second sample. There are two limits and charging stops at whichever arrives
first: `0x07B9` bits 6:0 (the DSDT's `CGLM`) and a fixed voltage target of
16800 mV at `0x0522`, about 4.175 V/cell. At the default of 80 the voltage
target arrives first, which is why every test below, all at 80, saw nothing.
Settings above roughly 75 therefore do nothing, and the EC compares against its
own state of charge, not the reported capacity. `hydroc16g1_descriptor` claims
`UNIWILL_FEATURE_BATTERY_CHARGE_LIMIT` again. Full record:
`tools/diagnostics/hydroc16_g1/CHARGE-CEILING-TRIGGER-CHAIN.md`. Still open: `CHARGE_CTRL_REACHED` at the
stop, the 47-vs-60 gap, a clean run with 60 set before AC is attached, and
whether the charging profile interacts (every run so far was on Stationary).

The 2026-08-30 conclusion below is kept as the record of how the default hid
the threshold. **Its conclusion is superseded.**

**ANSWERED 2026-08-30 (superseded): the threshold is never enforced.** A full cycle was
logged with `tools/diagnostics/hydroc16_g1/charge_ctrl_watch.py`. With `0x07B9` holding **80% unchanged
throughout**, the pack charged **76% → 100% without pausing**, and
`CHARGE_CTRL_REACHED` (bit 7) **never armed at any sample, including at 100%**.

That closes three hypotheses at once. The EC does not clobber the threshold —
the register held `0x50` for the entire run. It is not hysteresis — charging
never stopped. And the value is not being lost — it is read back correctly the
whole time. The EC stores the threshold and **never evaluates it**: the same
shape as the inert lightbar registers in [the chassis notes](../../../vendors/chassis/uniwill/README.md), where writes are accepted and read
back correctly while driving nothing.

**Root cause: we claimed the feature ourselves.** `charge_control_end_threshold`
exists because `hydroc16g1_descriptor` set `UNIWILL_FEATURE_BATTERY_CHARGE_LIMIT`
— a DMI-table assertion carried over from sibling chassis. Nothing in the EC
advertises charge-limit support: `UNIWILL_FEATURE_*` is a driver-side mask, not
an EC read, and **`0x078E` bit 3 is `CHARGING_PROFILE`**, the Trickle/Long_Life
feature, not a charge-limit capability. An earlier note in this section called it
a capability bit; that was a mislabel.

The bit has been dropped from the descriptor, exactly as `LIGHTBAR` already was
in the same struct and for the same reason. `charge_control_end_threshold` is a
*standard* interface — leaving it exposed meant GNOME, TLP and anything else
reading it reported a battery limit that did not exist. A missing feature is
discoverable; a limit that silently does nothing is worse than none, because it
is why someone leaves a machine plugged in permanently.

**Two dead ends, recorded so they are not re-run.** The overlay's
"charge-limit-mode flag" at `0x0497` bit 5 reads clear, but `0x0497` is in the
`0x04xx` live window that discards writes and is named by no upstream driver. And
the April tree's claimed hardware interlock at `0x0984` bit 3 reads set — but
`0x0980`–`0x098F` is **sixteen consecutive `0xFF` bytes**, the signature of
unmapped address space, where every bit reads as 1. That comment predicted bit 7
would never arm, and it was right, but the register it blamed is not evidence of
anything. A prediction matching an observation is not confirmation when the
instrument would produce that reading regardless.

Bonus: real cycle count lives at `0x04A6`/`0x04A7` (reads 65) while sysfs `cycle_count`
reports 0.

### 3.6 Fans ✅ verified — a userspace fan curve works

Pressing the profile button while the BIOS has it set to **fan profiles** moved seven
registers. Every one of them is already named in `uniwill-acpi.c` — the answer was in
our own vendored driver the whole time, in a header nobody had read.

| Register | Driver name | Observed |
|---|---|---|
| `0x0751` | `EC_ADDR_MANUAL_FAN_CTRL` | `0x00` → `0x40` = `FAN_MODE_BOOST` |
| `0x075B` | `EC_ADDR_PWM_1` | `0x3C` → `0xC8` (60 → 200) |
| `0x075C` | `EC_ADDR_PWM_2` | `0x3C` → `0xC8` |
| `0x0768` | `EC_ADDR_SWITCH_STATUS` | `0x00` → `0x04` = `FAN_BOOST_STATUS` |
| `0x0464` | `EC_ADDR_MAIN_FAN_RPM_1` | `0x06` → `0x11` (RPM high byte) |
| `0x046C` | `EC_ADDR_SECOND_FAN_RPM_1` | `0x06` → `0x12` |
| `0x0417` | **unidentified** | `0x00` → `0xC0` |

`0x0751` decodes as:

```
bits 2:0   FAN_LEVEL_MASK      fan level
bit  4     FAN_MODE_TURBO
bit  5     FAN_MODE_HIGH
bit  6     FAN_MODE_BOOST      <- what the button sets
bit  7     FAN_MODE_USER       <- manual control
```

**PL4's live mirror is half-scale too.** `get_power_limits` doubled `pl4_setting` for
half-scale storage but read `pl4_live` (`0x046F`) raw, so the UI showed "live 60 W"
beside a 120 W setting and "125 W" for a 250 W firmware default. Confirmed by request:
200 W stored as raw 100. Both fields now scale identically.

**PWM scale is 0–200, not 0–255.** `PWM_MAX = 200`, and the driver rescales for hwmon
with `fixp_linear_interpolate(0, 0, PWM_MAX, U8_MAX, value)`. That predicts the measured
values exactly: 60 → 76 and 200 → 255, matching the `pwm1` readings on both sides of the
press. Anything writing a raw 0–255 duty into `0x075B` would be 27% off.

**`0x0768` bit 2 is readable state**, so the UI can show whether fan boost is on —
including when the *button* turned it on rather than us.

**Correction: the fan curve is not at `0x0786`–`0x078A`.** That was carried over from a
tuxedo-drivers comment and is wrong for this chassis; those registers did not move.
The real curves are 16-point tables (`FAN_TABLE_LENGTH = 16`):

| Table | Address |
|---|---|
| CPU temp start / end | `0x0F10` / `0x0F00` |
| CPU fan speed | `0x0F20` |
| GPU temp start / end | `0x0F40` / `0x0F30` |
| GPU fan speed | `0x0F50` |

**The OEM's own curves are in `openchassis-driver/`, and they fit the register layout.**
`Eluktronics Control Center.zip` carries the *deployed* service tree, which contains
`UserFanTables/DefaultFanTable_{Office,Gaming,Turbo}.json` — three 16-point curves,
matching `FAN_TABLE_LENGTH = 16` exactly:

| Mode | Max duty | `*Temp_DefaultMaxLevel` |
|---|---|---|
| Office | 55 % | 8 |
| Gaming | 90 % | 11 |
| Turbo | 100 % | 11 |

Each point is `{UpT, DownT, Duty}` — rise threshold, fall threshold, duty percent — so
the curves carry hysteresis, and `Duty` is 0–100 while the register is 0–`PWM_MAX`
(200). Register value = `Duty * 2`.

Two traps in this material. The installer's *per-chassis* `UserFanTables/PH4*/PH6*`
directories are **not this machine**: every set tops out at PL1 40–60 W against our
measured 75 W default, and `EC_ADDR_PROJECT_ID` (`0x0740`) reads **`0x19`**, one past
the end of the driver's table, which stops at `0x18`. Those are older, lower-power
chassis. And this is vendor data — if any of it is used verbatim, it does not become
MIT by being copied into an MIT tree. Deriving our own curves informed by the shape is
the clean route; `openchassis-driver/` is already excluded from the tester bundle.

**Measured: the stock curve has a real zero-RPM band, and it ends near 55 °C.**
Observed 2026-08-29 on AC at idle: both fans at 0 rpm with `PWM_1`/`PWM_2` reading 0
and `0x0751` at `0x00` (automatic, no BOOST, `FAN_MODE_USER` clear) while the CPU sat
at 50–51 °C; the fans engaged as it reached ~55 °C. So 0 rpm at idle is correct
behaviour, not a stall — worth knowing before diagnosing one. It also constrains any
userspace controller: a duty *floor* applied unconditionally would spin the fans in a
band where the firmware deliberately does not, making the machine louder than stock for
no thermal benefit. One point is not a curve, but it is the first measured one.

**VERIFIED 2026-08-30: the universal-fan-control path works, and it is
reversible.** The previous null result was void — it ran while `0x0741` bit 0 was
clear ([the chassis notes](../../../vendors/chassis/uniwill/README.md)), so the EC was ignoring everything. Repeated with that bit confirmed
set, in four bounded steps:

1. **Read the tables first.** `0x0F00`–`0x0F5F` came back as 96 bytes of `0x00`.
   That is *mapped and empty*, not absent: `0x0F60` reads `0x84` and `0x0F80`
   reads `0x02`, while genuinely unmapped space on this EC reads `0xFF`
   (`0x0980`, `0x1000`, `0x1804`). Checking the neighbourhood is what
   distinguishes the two, and [the chassis notes](../../../vendors/chassis/uniwill/README.md) record what happens when you skip that.
2. **Establish the region is writable** with six single-byte writes, one per
   table, each restored (`tools/diagnostics/hydroc16_g1/fan_table_write_probe.py`). All six held.
3. **Populate a full curve while `0x07C6` bit 2 is still clear.** All 96 bytes
   verified on readback, and **the fans did not change** — confirming the tables
   are inert until the feature is enabled.
4. **Then enable it** (`tools/diagnostics/hydroc16_g1/fan_universal_enable_probe.py`).

The result was exact rather than merely suggestive. `pwm1` moved from 76 to
**102**, which is EC raw 80 — hwmon rescales `0`–`200` to `0`–`255` — and raw 80
is **40%**, our curve's point 2 (`UpT 50 / DownT 45 / Duty 40`). The CPU touched
50 °C, crossed `UpT 50`, and the EC selected that point. Temperature then fell to
48 °C and the duty **held at 40%**, because point 2's `DownT` is 45 and it had
not been crossed. The EC honoured both the duty and the hysteresis we wrote.

The 76 → 85 → 94 → 102 climb over ~6 s is the EC's own slew between duty steps,
not our table.

**`0x07C6` bit 2 is reversible**, unlike `FAN_MODE_USER`. Clearing it returned
firmware control cleanly and the machine went back to 30% / 1600 rpm.

**Order matters, and the intuitive order is the dangerous one.** The tables ship
empty and the enable bit ships clear. Setting the bit *first* hands the fans a
curve that reads zero at every temperature. Always populate, then enable. This is
only obvious once you have seen that the tables are empty — which is another
argument for reading before writing.

**Write an aggressive curve, not a quiet one.** `tools/diagnostics/hydroc16_g1/fan-curve-hydroc16.json` is ours
— derived from measurements here, not from the vendor `UserFanTables` (those are
for lower-power chassis, and copying them would not make them MIT). It ramps from
40 °C where the firmware is silent to 55 °C, and never commands below 30%. That
was chosen before reversibility was known: if the enable bit had turned out to be
one-way, the machine would have been stuck **loud rather than hot**. The safety
asymmetry in §3.6 runs in one direction, and a sensible-sounding quiet curve is
the genuinely risky choice.

**Dead ends, recorded.** `0x1804`/`0x1809` (`PWM_*_WRITEABLE`) read `0xFF`
through `ECRR` — unmapped, so upstream's "WMI interface only" is confirmed and
they are not a neglected fallback. The April tree's LED-PWM addresses
(`0x1102`, `0x1700`) read `0xFF` too.

### 3.7 Performance modes ✅ answered — they are not in the firmware

Windows shows Office / Balanced / Beast / Custom with a blue / green / purple / white
LED. None of it is EC state. The chain is:

```
button  ->  EC raises WMI 0xB0 (UNIWILL_OSD_PERFORMANCE_MODE_TOGGLE)
        ->  uniwill-laptop sparse_keymap  ->  KEY_F14
        ->  input device "Uniwill WMI hotkeys"
        ->  (on Windows) UniwillService decides the mode, writes it, sets the LED
```

With no service listening, **nothing happens**. Four button presses arrived as
`KEY_F14` while every register in `0x0400`–`0x04FF` and `0x0700`–`0x07FF` stood still
and the LED never moved. That is the whole mechanism: the EC *announces*, the host
*decides*. Contrast the fan-profile BIOS position (§3.6), where the EC acts alone.

`EC_ADDR_OEM_3` (`0x07A5`) looked promising — the driver defines `FAN_QUIET`,
`OVERBOOST` and `HIGH_POWER` there and never uses them — but writing every
combination changed nothing: not the LED, not the fans, not the live power envelope.

**That null is trustworthy because the instrument was validated.** Live PL1
(`0x046A`) tracked `60 → 45 → 90 → 60` against deliberate setpoint writes, so the live
window is a responsive readout, not a constant. Without that control the null would
have proved nothing — the same trap as reading RAPL's limit fields.

Two intermittent `write_verify` rejections on `0x07A5` were initially read as firmware
arbitration. They did not reproduce. They were EC-busy races, not logic. **Two samples
are not a pattern.**

**The profile LED is not on the keyboard matrix.** All 25 spare ITE 8291 cells were lit
with nothing visible outside the keys. It is EC-driven, and the only state reachable is
**white**, via the `0x0727` bit 6 custom-TDP latch — confirmed: latch on → white, latch
off → blue.

**No shipped config defines the per-mode power limits.** Office/Gaming/Turbo appear in
the service tree only as *fan* curves. The .NET assembly exposes `CPU_PL1Maximum`,
`CPU_PL2Maximum` and `CPU_PL4Maximum`, which suggests the service derives each mode's
limits at runtime from BIOS/EC-reported maxima rather than reading constants. There is
nothing to copy, which is a real answer: our preset values are legitimately ours to
choose.

**Consequence:** presets are ours to define. Listen for `KEY_F14`, advance through named
PL1/PL2/PL4 + cTGP bundles, apply through the path already verified to the watt. Since
every preset arms the latch, the physical LED stays white throughout — the machine is
always "Custom" from the EC's point of view, and the UI should say so rather than imply
the LED tracks our modes.

### 7. Open questions

1. **Why do the charging profiles have no observable effect?** The register write is
   identical to tuxedo-drivers' and the mapping is confirmed, yet neither `Trickle` nor
   `Long_Life` caps charging over a full cycle (delivered/reported 1.00–1.07 at
   4.21 V/cell). Hypothesis: a long-horizon hold-low policy invisible to one cycle.
   **Do not present these as percentage caps.**

2. **Superseded 2026-10-03 — the threshold is enforced below the voltage
   ceiling; see §3.2.** The original entry, measured only at the default 80:
   **Answered: the charge threshold is never enforced.** Measured over a full
   cycle (§3.2) — the register held 80% while the pack charged 76% → 100% and
   `CHARGE_CTRL_REACHED` never armed. Not a clobber, not hysteresis: the EC
   simply does not evaluate it. `UNIWILL_FEATURE_BATTERY_CHARGE_LIMIT` was our
   own assumption and has been dropped from the descriptor. What remains genuinely
   open is whether *any* gate exists that would switch enforcement on; both
   candidates found so far are dead ends, and neither is worth re-running.

3. **The 30% shutdown.** Powers off at ~30% reported charge at idle, so not voltage sag.
   Discriminator: cell voltage at cutoff (~3.6 V/cell = a real reserve; ~3.0–3.2 =
   genuinely empty and the gauge reads high). `tools/diagnostics/hydroc16_g1/battery_watch.py` flushes per sample.

4. **Answered: fan duty control works** (§3.6). The universal-control path
   (`0x07C6` bit 2 + the `0x0F00`–`0x0F5F` tables) drives the fans from a
   userspace-written curve, honouring both duty and hysteresis, and the enable
   bit is reversible. What remains is turning that into a supervised daemon
   feature rather than a probe.

5. **LPP dock readback.** The RX characteristic carries ASCII and framed replies on the
   same channel, notifications can arrive fragmented, and `FE 31 05 02 EF` (opcode `0x31`,
   payload `0x05`) is unexplained. Control Center has `strPumpStatus` and `LCPUMP_DUTY`,
   so state is readable and the pump may take a duty rather than four discrete modes.

6. **LPP RGB.** Unknown whether the dock even has addressable lighting. The only lead is
   the init frame `FE 1E 01 00 B8 FF 00 EF`, where `00 B8 FF` reads like an RGB triple
   and `0x1E` is documented here as "purpose unknown".

7. **Answered: the GPU mode is one byte in two EFI variables.** (This first
   said "and there is no ACPI mux at all"; there is one, in SSDT13. See the
   correction below.) Established read-only by capturing every EFI variable in
   each of the three BIOS modes and diffing (`tools/efivar_capture.py`; captures
   committed as `mux-{hybrid,dgpu,igpu}.json`):

   | Mode | `UniWillVariable[0x62]` | `TpvSetup[0x01]` |
   |---|---|---|
   | iGPU only | `0x01` | `0x01` |
   | dGPU only | `0x02` | `0x02` |
   | Dynamic / Hybrid | `0x04` | `0x04` |

   Across all three captures **exactly one byte varies in each variable** and the
   values are powers of two. The trailing `0x55` of the 180-byte
   `UniWillVariable` blob is identical in all three, so **there is no checksum**
   over it — which was the specific thing that would have made a byte-level
   write dangerous.

   The two variables mirror each other; a write that set only one would leave
   firmware state inconsistent. `UniWillVariable` carries `PROJECT_ID` `0x19` at
   offset `0x0A`, confirming it is the Uniwill chassis config block.

   **CORRECTED 2026-12-03: there is an ACPI mux, in an SSDT.** The search
   below covered only the DSDT. SSDT13 in the April dump
   (`openchassis-driver/Misc/ssdt13.dsl`) is NVIDIA's display-switching table,
   OEM ID `NvDDS`, table ID `NvDDSN20`. It has `MXDM`, the mux display-mode
   method: `MXDM(0)` returns `DPMF`, and `MXDM(1..4)` stores the mode in `SDMF`
   and raises SMI `0xB8` for the BIOS to switch. `DPMF` is an 8-bit field in the
   DSDT's `TPNV` region, which is in system memory. This is the mechanism
   MechControl-RE (github.com/Liddo-kun/MechControl-RE, `src/optimus.h`) uses
   to turn on **Advanced Optimus** under Windows. In hybrid mode the BIOS loads
   the table but leaves `DPMF` at 3, so NVIDIA's driver offers no live switch;
   with `DPMF` at 4 when the driver starts, it does. The byte resets at every
   boot, so they write 4 at each start, after checking that the GPU's PCI ID sits
   in the two bytes before it.

   **What that changes here: nothing on Linux, so far.** Advanced Optimus is
   NVIDIA's Windows driver acting on `DPMF`; the Linux driver does not implement
   dynamic display switching, so writing 4 there gives it nothing to act on.
   The BIOS menu's mode is still the one byte in two EFI variables above, and
   still needs a reboot. `MXDM`'s set path would ask the BIOS to move the panel
   between GPUs at runtime, but it is untested, it raises an SMI, and Linux
   compositors do not expect the panel to change GPU under them. Reading
   `MXDM(0)` is harmless, but the table is probably only loaded in hybrid mode.

   The original finding, kept for the record of what was searched:

   **There is no runtime path.** No `MXDS`/`MXMX`/`GMUX`/`NVOP` method anywhere
   in the DSDT, and **zero** NVIDIA `_DSM` GUIDs (`NBCI`, Optimus), so this is
   not Advanced Optimus either. `\_SB.AMW0.OEMG`'s only spare GPU slot
   (`SAC1=0x0300`, `SA00=3`) returns a hardcoded `0xFF`. Windows' Control Center
   must be writing these same variables and prompting a restart — which is
   exactly what its `GPUmodeSetWarning` string is for. The BIOS applies the byte
   at POST, so **a reboot is required in any implementation**; nothing here
   enables dynamic switching. *(Superseded in part: true of the DSDT and of the
   EFI-variable mode, wrong about there being no ACPI mux. See above.)*

   **This retires "the highest-stakes write in the project".** There is no MUX
   write to get wrong. What remains is an EFI variable write, whose risk profile
   is different from everything else here: EC RAM is volatile and a power cycle
   restores factory defaults, but **EFI variables are not**, so that backstop
   does not apply. Mitigating facts: no checksum, the BIOS can always set the
   mode back, and we now hold all three values *as the firmware itself wrote
   them* — so an implementation need never invent a value.

   **envycontrol was never the tool.** It configures which GPU the graphics
   stack renders on; it cannot drive hardware routing on any laptop. Its failure
   here was never evidence about this machine.

   Two consequences worth knowing. In **dGPU-only the Intel GPU disappears from
   the PCI bus entirely** (`00:02.0` is gone) — no PRIME, no Intel VAAPI, and the
   dGPU drives the panel at idle. And on this chassis the external outputs are
   wired to the dGPU, so **iGPU-only kills external displays**.

8. **`0x0730` = 75** — a second copy of the PL1 value. Purpose unknown.

9. **Do the `INOU0000:00` platform toggles survive a power cycle?** Believed yes,
   unverified.

10. **Chin bar** — modes `03`/`04`/`05` confirmed and `11` dead (DESIGN.md §3.3). Mapping Control
    Center's effect set `[1,2,3,5,9,13,32]` onto firmware modes is still open.

---

## From HANDOFF.md

### CPU power limits: a latch, a half scale, and a quantiser

```
0x0727 bit 6   custom-profile latch — TDP writes are ignored without it
0x0727 bit 7   "double PL4" — set on this machine
0x0783 PL1     sustained  (watts, 0 = firmware default)
0x0784 PL2     boost
0x0785 PL4     peak — HALF SCALE when 0x0727 bit 7 is set
0x046A/B/E/F   the LIVE mirror — PL4 is half-scale HERE TOO
```

Half-scale storage means **odd watts do not exist**: ask for 125 and the
register holds 62, reads back 124, and the profile disagrees with the hardware
forever. `Hardware.normalize()` snaps intent before writing, comparing *and*
persisting. Verified to the watt against the RAPL **energy counter** — the RAPL
limit fields report 205 W regardless, because the EC enforces outside the MSR
path.

### Open questions, as they were left

**Fan control — answered. A userspace fan curve works.** Registers:

```
0x0751  MANUAL_FAN_CTRL   b2:0 level, b4 TURBO, b5 HIGH, b6 BOOST, b7 USER
0x075B/C  PWM_1/2         0..200 (PWM_MAX), hwmon rescales to 0..255
0x07C5  UNIVERSAL_FAN_CTRL  b7 SPLIT_TABLES  (see below -- the name is right)
0x07C6  AP_OEM_6            b2 ENABLE_UNIVERSAL_FAN_CTRL
0x0F00/10/20  CPU DownT / UpT / Duty   16 points each
0x0F30/40/50  GPU DownT / UpT / Duty
```

Verified 2026-08-30 with `0x0741` bit 0 confirmed set — the earlier null ran with
it clear and was void. `pwm1` moved 76 → 102, which is EC raw 80 = **40%**,
exactly our curve's point 2 (`UpT 50 / DownT 45 / Duty 40`), selected when the CPU
touched 50 °C and **held at 40% as it fell to 48 °C** because `DownT` 45 had not
been crossed. Both the duty and the hysteresis we wrote were honoured.
**`0x07C6` bit 2 is reversible** — unlike `FAN_MODE_USER`.

Three things to know before touching it:

* **Populate the tables BEFORE setting the enable bit.** They ship empty
  (96 bytes of `0x00`) and the bit ships clear. Enabling first hands the fans a
  curve that reads zero at every temperature.
* **Write an aggressive curve, not a quiet one.** If an enable bit ever turns out
  to be one-way, stuck-loud is recoverable and stuck-hot is not.
* **`0x1804`/`0x1809` read `0xFF` through `ECRR`** — unmapped. Upstream's "WMI
  interface only" is confirmed; they are not a fallback anyone is neglecting.

Tools: `tools/diagnostics/hydroc16_g1/fan_table_write_probe.py` (is the region writable — bounded, restores),
`tools/diagnostics/hydroc16_g1/fan_universal_enable_probe.py` (enable, observe, restore, and measure
reversibility), `tools/diagnostics/hydroc16_g1/fan_curve.py --read/--write`, `tools/diagnostics/hydroc16_g1/fan-curve-hydroc16.json` (ours,
not vendor data).

**Performance modes: answered — they are not in the firmware.** The button
raises WMI `0xB0`, `uniwill-laptop` maps it to `KEY_F14`, and nothing else
happens; on Windows the OEM service decides. We listen for the keypress and
apply our own presets. §3.7.

**Low EC RAM (0x00-0xFF) is a fourth address space, and it is now partly
mapped -- `tools/diagnostics/hydroc16_g1/lowec_probe.py`.** Everything else in this project reaches the EC
through `\_SB.INOU.ECRR/ECRW` (MMIO) or `\_SB.AMW0.WMBC` (WMI); both land in
the *extended* space and neither can see below 0xFF. The standard ACPI EC space
lives there, reachable via `ec_sys` at `/sys/kernel/debug/ec/ec0/io`, and
tuxedo-drivers uses it as the mailbox that drives the extended window.

Decoded 2026-09-28 from one dump plus a 140-sample survey across a 1938 -> 1530
mA taper, by matching bytes against sysfs values read at the same moment:

| bytes | contents |
|---|---|
| `0x02-0x03` | design capacity, mAh LE16 (6400) |
| `0x04-0x05` | full-charge capacity, mAh LE16 (5800) |
| `0x34-0x35` | **charge current, mA LE16** |
| `0x36-0x37` | `charge_now`, mAh LE16 |
| `0x38-0x39` | voltage, mV LE16 |
| `0x6A`, `0x6B` | PL1, PL2 watts (mirrors `0x0783`/`0x0784`) |
| `0xA4-0xA5` | a second copy of the current |
| `0xAB`, `0xAC` | capacity percent, duplicated |

**`0x35` is the high byte of the current register, not a disguise mechanism.**
A user reported that holding it with a write loop "freezes current_now at a
suppressed value while charge_now keeps rising", and read that as the machinery
behind the phantom climb. It is simpler than that: writing the high byte of the
current register caps the number handed to the OS, and charging was never
affected. That is a userspace lie, not evidence the EC tells the same one.

**It does give the phantom a signature at the source.** During a real event the
prediction is `0x34-0x35` reading 0x0000 while `0x36-0x37` keeps climbing --
the EC advancing its own charge counter with no current behind it. If
`0x36-0x37` freezes too, the climb is happening further up and the counter is
innocent. Nobody has caught a phantom with this instrumentation yet.

**A single dump cannot tell a decode from a coincidence.** `0xA9` read `0x59`
while capacity was 89%, which looked conclusive. It never moved while capacity
climbed to 91%. The survey exists because of that class of error, and it caught
this one in its first run.

Still unidentified and worth a look if anyone is down there: `0x49` (27-31),
`0x4C` (50-57) and `0x65` (179-191) all move continuously and look like
thermal or fan telemetry; `0xAD` increments about once a second; and
`0xC0-0xD0` mirrors the structure of `0x00-0x10` with different values (4400
in both capacity slots) despite there being only one battery in
`power_supply`.

**Charging modes do nothing observable, and the EC claims they do.** Neither
`Trickle` nor `Long_Life` caps charging over a cycle. Do not present them as
percentage caps.

`0x078E` bit 3 is the vendor's **capability flag** for the charging profiles.
tuxedo-drivers gates `uw_has_charging_profile()` on exactly that read; mainline
defines `CHARGING_PROFILE BIT(3)` and never reads it, which is why we assert
`BATTERY_CHARGE_MODES` from DMI instead. Measured 2026-09-06: `0x078E` = `0xFC`,
so **bit 3 is set** -- the EC advertises support for profiles that do nothing.

That byte is trustworthy, and it was worth checking, because `0xFC` is one bit
away from the `0x0984` failure. Two things clear it: `0x0780`-`0x079F` reads
`0x00` everywhere else (unmapped space reads `0xFF`, so this is a real value in
an otherwise empty window), and `0x0783`/`0x0784` in the same dump held `0x23`
and `0x2D` -- 35 W and 45 W, matching the running PL1/PL2 exactly. It is a
capability flag and not live state: switching Stationary -> High Capacity via
`charge_types` and re-reading left bit 3 set.

**Our write is not the problem.** `uw_set_charging_profile()` reads `0x07A6`,
masks `~(0x03 << 4)`, ORs in `profile << 4`, writes it back. Byte for byte what
`tools/diagnostics/hydroc16_g1/charge_profile_probe.py` and `openchassis` do -- no init step, no enable bit, no WMI
call, nothing to re-apply beyond resume. If the profiles work anywhere, they
work with this write, so "we are driving it wrong" is closed.

**tuxedo-drivers has no numeric charge limit for Uniwill at all.** `0x07B9`
appears nowhere in it; the only `charge_control_end_threshold` in the tree is
Clevo's FlexiCharger, a different platform. On the reference implementation
Uniwill battery care *is* the profiles, which suggests `0x07B9` may be vestigial
across the line rather than only on this SKU.

Their per-board exclusions are `PF5PU1G`, `LAPQC71A`, `LAPQC71B` and `A60 MUV`
-- no Stellaris, and Stellaris is Uniwill (every SKU lands in
`uniwill_keyboard.h`/`uniwill_leds.h`, none in the Clevo files). So Tuxedo ships
these profiles on Stellaris 16 gated on nothing but that bit. Whether they do
anything *there* is unknown to us and is the open question with them.

> **RETRACTED 2026-09-24.** Two independent reports, one of them on a
> **HYDROC-16 G1** -- the same board -- say Stationary *does* work: charging
> slows near 80%, stops entirely around 82-83%, and the reported percentage
> then climbs to 100% at roughly 2% every 5-10 s with `current_now` at **zero**
> the whole way, ending at "Fully charged". The disguise is below the OS, so
> every consumer of `power_supply` telemetry sees a normal full charge.
>
> **Our run could not have seen it.** The first sample of 2026-09-07 reads
> `ac=1, status=Charging, cap=61%, 4998 mA` -- the probe wrote the profile into
> a cycle that was already running. That is exactly the plug-in-latch caveat
> the same run's summary carried and nobody acted on. Our own negative control
> agrees: raising to High Capacity after Stationary settled produced no resume,
> which means that 100% was genuinely full, which is what you get when the
> ceiling never armed.
>
> So the measurements below stand as measurements and are withdrawn as a
> conclusion about the hardware. What they establish is that *an unarmed cycle*
> charges normally -- not that the profiles do nothing.
>
> Reported arming conditions, still confounded: the profile selected **before
> the charger is connected**, and a prior discharge to <5%. One report notes
> the deep discharge was needed; neither isolates it from the plug-in ordering.
>
> **Three runs separate them**, and a discharge to shutdown provides the first
> for free:
>
> | run | deep discharge | profile set before plug-in | isolates |
> |---|---|---|---|
> | A | yes | yes | nothing — both conditions met |
> | B | yes | **no** (plug in first, then select) | the deep discharge alone |
> | C | **no** (stop around 40%) | yes | the ordering alone |
>
> A arming while B and C do not means both are needed. B arming alone means
> the ordering is irrelevant. C arming alone means the deep discharge is
> folklore. Running only A — which is what everyone does, because it is what
> the report describes — can never distinguish them.
>
> **And the reporter is on different hardware.** Their board is an XMG NEO 16 /
> TongFang `X6AR5xxY`. A negative result here does not contradict them.
>
> Method note for anyone repeating this: `charge_now` here moves in exact
> 64000 uAh steps -- exactly 1% of `charge_full` -- so it is derived from
> `capacity`, not an independent coulomb count. An implied-current figure
> computed from it is the faked number restated. `current_now == 0` during a
> rising percentage is the part that cannot be explained away.

**Measured 2026-09-07, on a cycle that could not arm the ceiling:**
`tools/diagnostics/hydroc16_g1/charge_profile_probe.py`, 512 samples over 2 h 11 m. Charge to termination
under Stationary, then raise the profile twice without discharging -- if a
lower profile terminated lower, the pack would sit below the higher profile's
target and the charger would have no choice but to restart.

| profile | settled (31 samples / 300 s at 0 mA) | resumed on raise |
|---|---|---|
| Stationary | 16677000 uV = **4.1692 V/cell** | -- |
| Balanced | 16677000 uV = **4.1692 V/cell** | no |
| High Capacity | 16654000 uV = **4.1635 V/cell** | no |

Stationary and Balanced are identical to the microvolt. The whole spread is
5.7 mV/cell against a measured reproducibility of ~12 mV within a session and
~47 mV across sessions, and High Capacity settled *lower* than Stationary --
the wrong direction for any care mechanism, which is what noise looks like.
Every leg ended `charge_now == charge_full == charge_full_design == 6400000`,
and every settled reading carried `threshold: 80, reached: 0` at a genuinely
terminated pack, reproducing 2026-08-30 independently under all three profiles.
Raw data: `tools/diagnostics/hydroc16_g1/charge-profiles.csv`, `tools/diagnostics/hydroc16_g1/charge-profiles.json`.

`0x07C6` read `0x04` on all 512 samples -- bit 2, the fan-control enable, and
nothing else ever. **ERM never armed** through a full charge and forty minutes
of terminated float, so that lead is closed for the charge phase.
`BATTERY_CHARGE_FULL_OVER_24H` (bit 3) never set either, but that needs a night
plugged in to mean anything: worth one `tools/diagnostics/hydroc16_g1/ec_poke.py read 0x07C6` after one.

**This closes nothing.** The run above measured an unarmed cycle. Four things
remain untested, and the result
above must not be read as more than it is:

- **The floor** -- the recharge threshold. A profile that lets the pack fall to
  80% before topping up is real battery care, and it is invisible to every
  measurement we have taken, because a floor does not matter at the ceiling.
  Invert the trick to test it: discharge to ~85%, plug in under High Capacity,
  then step down to Stationary and watch for charging to *stop*.
- **The discharge cutoff** -- whether a profile reserves capacity at the bottom.
  Motivated by a reported ~30% power-off that nobody actually observed. `last -x`
  shows 44 unclean shutdowns since May against 636 boots, spread over 13 hours
  of the day and tapering 16 (Jun) -> 3 (Aug) -> 2 (Sep), which tracks this
  project stabilising rather than the pack. UPower is set to act at 2%
  (`PercentageAction=2.0`) and no battery-critical action appears anywhere in
  the journal. Discriminator unchanged: cell voltage at cutoff, ~3.6 V/cell =
  real reserve and therefore policy, ~3.0-3.2 = the gauge reads high.
  `tools/diagnostics/hydroc16_g1/battery_watch.py` flushes per sample, so it survives the power-off.
- **A plug-in-latched profile.** If the EC only evaluates the profile when the
  charger is connected, the mid-charge raises prove nothing. Rerun with
  `--order high_capacity,stationary` and unplug/replug after the switch.

`tools/compat_probe.py` should report `0x078E` bit 3 read-only for sibling chassis --
it is a runtime capability check we could use instead of a DMI assertion.

**Superseded 2026-10-03: the charge threshold works below a ~4.175 V/cell
ceiling,** and the descriptor claims `BATTERY_CHARGE_LIMIT` again. At 80 the
voltage ceiling arrives first, which is what the run below measured; at 60 the
threshold stopped the charge at 3.93 V/cell. See §3.2 and
`tools/diagnostics/hydroc16_g1/CHARGE-CEILING-TRIGGER-CHAIN.md`. The original entry follows.

**The charge threshold is never enforced — answered, and the feature dropped.**
A full cycle logged on 2026-08-30 with `tools/diagnostics/hydroc16_g1/charge_ctrl_watch.py`: with `0x07B9`
holding **80% unchanged**, the pack charged **76% → 100% without pausing**, and
`CHARGE_CTRL_REACHED` never armed at any sample, including at 100%. Not a
clobber (the register never moved), not hysteresis (charging never stopped), not
a lost write (it read back correctly throughout). The EC stores the threshold and
never evaluates it.

`charge_control_end_threshold` existed only because `hydroc16g1_descriptor`
claimed `UNIWILL_FEATURE_BATTERY_CHARGE_LIMIT` — our own DMI assertion carried
over from sibling chassis. Nothing in the EC advertises it, and `0x078E` bit 3 is
`CHARGING_PROFILE`, not a charge-limit capability. The bit is now dropped, as
`LIGHTBAR` already was in the same struct, because that attribute is a standard
interface and GNOME and TLP were reading it too. See §3.2.

**The 30% shutdown.** Machine powers off at ~30% reported charge at idle.
Discriminator: cell voltage at cutoff (~3.6 V/cell = real reserve; ~3.0–3.2 =
gauge reads high). `tools/diagnostics/hydroc16_g1/battery_watch.py` flushes per sample.

**GPU MUX — answered. One byte, two EFI variables, no ACPI path.**

| Mode | `UniWillVariable[0x62]` | `TpvSetup[0x01]` |
|---|---|---|
| iGPU only | `0x01` | `0x01` |
| dGPU only | `0x02` | `0x02` |
| Dynamic / Hybrid | `0x04` | `0x04` |

Found read-only: capture every EFI variable in each BIOS mode and diff
(`tools/efivar_capture.py`, captures committed). Exactly one byte varies in each
variable across all three modes, and `UniWillVariable`'s trailing `0x55` is
unchanged throughout — **no checksum**. The two mirror each other, so writing one
alone desyncs firmware state.

No `MXDS`/`MXMX`/`GMUX`/`NVOP` in the DSDT and no NVIDIA `_DSM` GUIDs, so there
is no runtime switch and this is not Advanced Optimus. Windows writes the same
variables and reboots — that is what Control Center's `GPUmodeSetWarning` is.
**Any implementation still needs a reboot.**

**Corrected 2026-12-03: that searched only the DSDT.** SSDT13 is NVIDIA's
`NvDDSN20` display-switching table, with `MXDM` (get `DPMF`; set via `SDMF` and
SMI `0xB8`) and `DPMF` in system memory (DSDT region `TPNV`). MechControl-RE uses
it for Advanced Optimus under Windows: in hybrid mode the BIOS leaves `DPMF` at
3, and NVIDIA's driver switches live when it reads 4. **On Linux it changes
nothing yet** — NVIDIA's Linux driver has no dynamic display switching, so the
EFI-variable mode and its reboot remain the way here. The full note is in
§7.7. Do not call `MXDM`'s set path casually: untested, an SMI, and a
panel changing GPU under a running compositor.

**envycontrol was never the tool** — it configures which GPU the stack renders
on, not hardware routing. Its failure was never evidence about this machine.

**The EC's volatility backstop does not apply here.** A power cycle restores EC
defaults; EFI variables are non-volatile. Only ever write values the firmware
itself produced — all three are recorded above — and never invent a fourth.

Also: in dGPU-only the **Intel GPU leaves the PCI bus entirely**, and the
external outputs are wired to the dGPU so **iGPU-only kills external displays**.

### Next, as it was left

Items still open when G1 work stopped (the rest were done, or moved to DESIGN.md):

2. **Answer the emergency-override question.** With universal control on, the EC
   is running *our* table, and [the chassis notes](../../../vendors/chassis/uniwill/README.md) established the firmware's own ramp lives on
   the same loop we are overriding. Nobody has tested whether it still saves you
   at Tjmax. That answer decides whether `MIN_DUTY` (currently 25%) can come
   down and the stock silent-below-55 °C band can come back — right now we give
   it up on purpose, and the UI says so.
3. **Charge threshold — works below the voltage ceiling (2026-10-03).** The
   earlier "not enforced" was an artefact of testing only at the default 80.
   Feature bit restored. Open: `CHARGE_CTRL_REACHED` at the stop, the 47-vs-60
   gap, a clean run with 60 set before AC, profile × threshold interaction, and
   `0x07D0` (the lower threshold, never read). See §3.2.

### `0x07C5` bit 7 (SPLIT_TABLES): what it actually does

Raised because the Windows per-mode dumps read `0x07C5 = 0` in all four
modes while this project sets bit 7, and an unexplained divergence in the fan
path is worth closing. Traced in EC `117.ELUK`.

**The kernel driver is no help.** `uniwill-acpi.c` defines
`SPLIT_TABLES BIT(7)` and never references it again -- zero uses outside the
`#define`. The name is transcribed from Uniwill's header, not derived from
behaviour.

**The firmware settles it.** At `bank3:0x8F58` there is a three-condition
gate, and all three must pass:

```
8F58  MOV DPTR,#0x07C5 / MOVX A / ANL A,#0x80 / JNZ +3 / LJMP 0x9088
8F63  LCALL 0xD00C  -> reads 0x0741 & 0x01   (ENABLE_MANUAL_CTRL)
      JNZ +3 / LJMP 0x9088
8F6B  MOV DPTR,#0x07C6 / MOVX A / ANL A,#0x04 (ENABLE_UNIVERSAL_FAN_CTRL)
      JNZ +3 / LJMP 0x9088
8F76  ... reached only with all three set
```

So bit 7 is not an independent feature flag. It is one of three enables for a
distinct code path, alongside the kernel driver's master switch and the
universal-fan-control enable.

**And the two paths differ in exactly the way the name promises.** The
bit-7-clear path at `0x9088` runs the check once, from `0x0670`, writing one
target at `0x0672`. The bit-7-set path at `0x8F76` runs it twice, mirrored:

| | first fan | second fan |
|---|---|---|
| guard | `0x1804` | `0x1809` |
| input | `0x0461` | `0x0469` |
| target | `0x0672` | `0x0673` |

Identical instruction sequence, different registers. With bit 7 clear the EC
drives one combined result; with it set, the two fans are handled
independently.

#### Conclusion: keep it set

Setting bit 7 is correct for what this project does. We write two different
tables -- the CPU and GPU curves genuinely differ, in the vendor's own data as
well as ours -- and independent handling is the only way both are honoured.

That Control Center leaves it clear is interesting rather than alarming: it
populates both tables too, so on Windows the GPU table may simply not be
consumed. Worth knowing if a fan question ever comes up, but it is not a
reason to match.

**Confidence.** The three-condition gate and the mirrored two-fan structure
are read directly from the instruction stream and are solid. That `0x0461`
and `0x0469` are the per-fan inputs is inference from position in the live
`0x04xx` window, not confirmed.

### The participant's method was never actually followed (2026-10-03)

Two arming conditions were reported from the outset: the profile selected
before the charger is connected, and **a prior discharge below 5%**. The
second was never tested. Not once, in a month.

The lowest charge in any log before tonight:

```
tools/diagnostics/hydroc16_g1/ceiling-test.csv       2026-09-28   35%
tools/diagnostics/hydroc16_g1/phantom-check.csv      2026-09-28   40%
battery-v.csv          2026-08-18   56%
tools/diagnostics/hydroc16_g1/charge-profiles.csv    2026-09-10   61%
tools/diagnostics/hydroc16_g1/wmi-ceiling.csv        2026-09-28   65%
tools/diagnostics/hydroc16_g1/chargectrl.csv         2026-08-23   87%
---------------------------------------
tools/diagnostics/hydroc16_g1/discharge-newpack.csv  2026-10-03    2%   <- first time below 5%
```

Thirty-three points short of the stated condition, across thirteen logs and
five weeks. Every "the threshold does nothing" result was produced without
meeting the precondition the only outside report said was required.

#### What tonight settles, and what it does not

**Ruled out:** the profile/threshold must be set before the charger is
connected. Tonight's threshold was changed with the charge already running
and the EC acted on it within one sample.

**Still confounded:** tonight was the first discharge below 5% *and* the
first threshold set below the voltage ceiling. Both firsts, one session.
Either could be what made the behaviour visible, and this run cannot
separate them.

#### The test that separates them

Run C from the matrix above, now with a specific target:

1. Discharge to about **40%** — below the threshold, well above 5%.
2. Set the threshold to **60**.
3. Charge, and integrate.

**Caps near a reported 47% again** → the deep discharge is irrelevant; what
mattered all along was setting the threshold below the voltage ceiling, and
the reported arming condition is folklore.

**Runs past, to the ceiling** → the deep discharge armed something, the
participant was right, and their XMG report describes this hardware after
all.

### The reference driver is not ahead on battery writes

**The reference driver is NOT ahead of the vendored one on battery writes.**
`openchassis-driver/uniwill-acpi.c` routes `0x07B9` through the `SCHG` ACPI method —
but **`SCHG` exists in no DSDT on this machine** (0 hits in both `dsdt.dsl`
and `openchassis-driver/dsdt.dsl`; it lives only in the never-loaded FIXCGLM overlay,
`openchassis-driver/acpi_table_fix.asl` / `Misc/ssdt12.dsl`). The reference driver is
older upstream plus April-session patches calling a method that does not exist in
this firmware. The overlay's *shadow-register map* does not survive testing either:
`0x0497` and `0x04AB` are live-window and unwritable, `0x087F` rejects writes,
and `0x07CD` is the overlay's own readback slot. Its "ECRW is dead" premise is
disproven in both directions (see §3.2). Also note the April tree names `0x07CC` `CHARGE_PRIO` while
newer upstream calls it `USB_C_POWER_PRIORITY` — that tree's register semantics
are local guesses and at least one is a mis-naming.
