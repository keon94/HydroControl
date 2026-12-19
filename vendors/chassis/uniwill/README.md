# The Uniwill chassis

What is known about the Uniwill (Tongfang) chassis the code in this package
drives: the kernel driver, the EC and how it is reached, and the corrections
that cost the most to learn. Most of it was measured on the HYDROC-16 G1
(see [`tools/diagnostics/hydroc16_g1/`](../../../tools/diagnostics/hydroc16_g1/README.md));
anything measured on the G2 says so, and everything else is a lead on another
machine, not a fact. Which registers each machine has, and what they mean, is
in `config/chassis/uniwill.yaml` and its brands' files.

## The kernel driver

The kernel's own `uniwill-laptop` (`drivers/platform/x86/uniwill`), built by
DKMS for each kernel with a machine's entry from `patches/chassis/uniwill/`
until the stock driver knows the machine. Kernel 7.3 is the first whose driver
has every feature the HYDROC-16 G2 uses; `tools/driver_check.py` checks a
release. It exposes the platform toggles under `INOU0000:00`, an hwmon named
`uniwill`, and the profile button as KEY_F14 on the `Uniwill WMI hotkeys`
input device. It sets the EC's host-control bit when it loads and clears it
when it unloads (see "`0x0741` bit 0" below).

`patches/` is GPL-2.0-or-later, because it is compiled into this GPL driver.

Read its source, `drivers/platform/x86/uniwill/uniwill-acpi.c`, at the running
kernel's tag before probing anything it might already handle. Its out-of-tree
relatives, `tuxedo-drivers` and `qc71_laptop`, cover machines it does not yet.
The HYDROC-16 G1's DSDT is in `tools/diagnostics/hydroc16_g1/dsdt.dsl`.

## Access layers

Five independent paths reach a Uniwill machine's hardware. They do not overlap.

| Layer | Reaches | Mechanism |
|---|---|---|
| `uniwill-laptop` sysfs | platform toggles, hwmon, battery | the stock driver, built by DKMS with this machine's entry from `patches/` |
| ACPI `ECRR`/`ECRW` | the entire EC address space | `acpi_call`, MMIO (G1 `0xFE410000`, G2 `0xFED50000`) |
| UEFI variables | the GPU mode | efivarfs; applied by the BIOS at the next boot (`engine/gpu/mode.py`) |
| hidraw feature reports | lightbar | `HIDIOCSFEATURE(9)`, 8-byte packets |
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
the machine's class in this package, which writes only registers its data in
`config/` marks `rw`, by name.

## Thermals, fans, platform toggles

Measured on the G1.

hwmon (`name` = `uniwill`): `temp1_input` CPU, `temp2_input` GPU (m°C), `fan1_input` /
`fan2_input` RPM, `pwm1` / `pwm2` 0–255 **read-only**.

`/sys/bus/platform/devices/INOU0000:00/`: `fn_lock`, `super_key_enable`,
`touchpad_toggle_enable`, `ac_auto_boot`, `usb_powershare_high` (all 0/1), and
`ctgp_offset` (GPU configurable TGP offset in watts).

**UI constraint:** `ac_auto_boot` and `usb_powershare_high` are mutually exclusive — the
driver rejects both on. Present as a three-way choice, not two independent switches.

## Corrections — do not re-tread these

Each of these was investigated and closed. They are recorded so nobody repeats them.
All were measured on the G1 unless marked. On the G2 they are strong leads, not facts.

| Path | Verdict |
|---|---|
| **EC lightbar registers** (`0x0748`–`0x074B` AC, `0x07E2`–`0x07E5` BAT) | **Inert on this model.** Writes are accepted and read back correctly but drive nothing. Setting `APP_EXISTS`, clearing `WELCOME`/`S0_OFF`, and writing RGB produced no visible change while the ITE 8233 kept cycling. `UNIWILL_FEATURE_LIGHTBAR` was removed from the device descriptor, so `uniwill:multicolor:status`, `rainbow_animation`, and `breathing_in_suspend` no longer appear. Drive the bar over hidraw only. |
| **64-byte HID output report** on the 8233 | Declared in the report descriptor and accepts writes (10 framings tried, all 65 bytes accepted), but produces no effect. Not the colour channel. |
| **`0x16` effect-selector family** | Wrong family — that is the ITE **8291 keyboard's** effect selector. The 8233 uses `08 22`. A 142-candidate sweep of `0x16` found nothing. |
| **Writing `0x046A`/`0x046B`** to set power limits | Accepted by `ECRW`, silently discarded. That window is the live readback. Write `0x0783`/`0x0784`. |
| **WMI mailbox as a special latch** | `WKBC`/`RKBC`/`SCMD` are a generic EC read/write channel (`FUNCTION_WRITE=0`, `READ=1`, `FEATURE_TOGGLE=5`). tuxedo-drivers sets the charging profile with a plain `0x07A6` read-modify-write, exactly as we do. There is no magic commit command. |
| **FIXCGLM overlay premise** ("ECRW→MMRW writes to CGLM are silently ignored") | **Disproven on this EC** (2026-08-27, `tools/charge_path_probe.py`, artifact saved). Plain ECRW writes to `0x07B9` and `0x07A6` land and hold for hours — and a discriminating re-test showed **WKBC writes `0x07B9` too**, so the premise fails in both directions. The overlay was never loaded here (stock SSDT12 is 14.8 KB; FIXCGLM is 338 bytes) and **`SCHG` exists in no DSDT on this machine**, so the reference driver's SCHG routing is dead without it. Its "shadow set" is not a set to write: `0x0497` and `0x04AB` are in the `0x04xx` live window and cannot be written, `0x087F` rejects writes, and `0x07CD` is the overlay's own GCHG scratch slot. See [`FINDINGS.md`](../../../tools/diagnostics/hydroc16_g1/FINDINGS.md) §3.2. |
| **`WQBA` WMI MOF** | Decodes to Microsoft's stock `AcpiTest_*` sample template (GUIDs `ABBC0F60`–`ABBC0F72`). `GetSetULong` is the generic pipe; no semantics. Command meanings live in `GamingCenter3_Cross.dll`. |
| **`ec_sys` / `/sys/kernel/debug/ec/ec0/io`** | The true EmbeddedControl region (`ECMP`) holds only `XSEC` at 0x40 and `DEVS` at 0x7B. Everything interesting is in the MMIO windows. |

**Process note:** the lightbar protocol and the TDP latch both came from published
drivers (`ite_8291_lb.c`, tuxedo-drivers) after extended blind probing. **Check prior art
before probing.**

---

### `0x0741` bit 0 is the master switch, and it sits above the TDP latch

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

### Sustained re-writes to the charge registers latched a bad state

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

### The EC needs 6 ms between accesses, and starving it stops the fans

**Reading EC registers too fast stops the fans.** Not writing — reading.
`tools/diagnostics/hydroc16_g1/fan_recover.py --report` performs ten reads and no writes, and the fans dropped to
0 rpm. They came back on their own a few minutes later with no power cycle, which is
the tell: this is a **transient starvation, not a latched state**.

**Correction to the first diagnosis.** This was originally written up as general
read-rate starvation. That does not survive contact with the evidence: `engine.server`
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

and calls `usleep_range(6000, 12000)` after **every** `ECRR` and `ECRW`. `vendors/chassis/uniwill/ec.py`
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

## What the EC forgets

Measured on the G1. On the G2, the performance mode (`0x0751`) is back at `0x10`
after every boot, so it is volatile too. The rest has not been measured there.

| Setting | Storage | Survives power cycle? |
|---|---|---|
| Keyboard effect / per-key | 8291 onboard flash (`save=1`) | **Yes** — restored by the keyboard itself |
| Lightbar colour/effect | 8233 RAM | No — now saved in the profile and re-sent by `engine.cli apply` |
| LPP fan / pump | dock RAM | No — the server's dock service re-sends intent on every reconnect |
| Charging profile (`0x07A6`) | EC RAM | **No** — observed reverting to `HIGH_CAPACITY` after reboot |
| Custom-profile latch (`0x0727` bit 6) | EC RAM | No |
| CPU power limits (`0x0783`/`0x0784`) | EC RAM | No |
| Charge threshold (`0x07B9`) | EC RAM | Restored by the driver on resume; enforced below the ~4.175 V/cell ceiling, see [`FINDINGS.md`](../../../tools/diagnostics/hydroc16_g1/FINDINGS.md) §3.2 |
| Platform toggles (`INOU0000:00`) | EC | Believed yes — unverified |

This corrects an earlier assumption that the EC keeps its own persistent copy. It does
not, at least for the charging profile — the reboot on 2026-08-18 reverted it.

**Windows solves this with `UniwillService`**, a background service whose job is
re-applying EC settings at boot. That is not installer scaffolding; it is load-bearing,
and OpenChassis needs the equivalent.

## Traps

**The driver's DMI table is not the whole story.** The installer refuses to run
off a HYDROC-16, deliberately. `tools/compat_probe.py` gathers evidence about a
sibling chassis read-only; a good result justifies adding a board to the
allowlist, never bypassing the guard.

**The EC accessor must stay serialised.** `/proc/acpi/call` is one global file.
`EC._lock` handles it; do not remove it. A garbled reply must raise
`ECUnavailable`, never `ValueError`.

**G1: `FAN_MODE_USER` (`0x0751` bit 7) is a one-way door.** Not on the G2, where
`0x0751` is the performance mode and `0xA0` (Office, bit 7 set) runs the fans
normally. Never carry a G1 register meaning across. Arming it takes the fans
off automatic and they stop, and *clearing the bit does not hand control back* —
only a power cycle does. `tools/diagnostics/hydroc16_g1/fan_write_probe.py` refuses to arm it without
`--i-will-power-cycle`.

**Never read the fan tacho registers** (measured on the G1; assume the same on the G2) (`0x0464/5`, `0x046C/D`) through `ECRR`.
It correlates with the fans stopping. hwmon reports the same values safely.

**G1: the EC lightbar registers are inert** (`0x0748`–`0x074B`). The lightbar is ITE
8233 over hidraw, full stop.

## `tools/compat_probe.py` — is another Uniwill laptop close enough?

The installer refuses to run on anything but a HYDROC-16 G1 or G2, and it should:
EC register layouts differ between chassis, and the same address that sets a
power limit here could mean something else on another board.

"Refuses to install" is not the same as "cannot work", though. Other
Uniwill/Tongfang machines share the EC and the ACPI accessors — the kernel
driver's own DMI table already covers TUXEDO, Schenker, Machenike and AiStone
boards. This gathers the evidence to decide, without writing anything.

On a working HYDROC-16, make a reference:

```bash
sudo python3 tools/compat_probe.py --save hydroc16.json
```

On the other machine, compare:

```bash
sudo python3 tools/compat_probe.py --compare hydroc16.json
```

It needs only `acpi_call` — not the kernel module, and not an install. It
**never writes**, and it skips the fan tachometer registers, which are the one
read known to stall this EC. It reports the DMI identity, whether the ACPI
accessors answer at all, `PROJECT_ID`, the EC ROM ID, and the capability bytes,
then says whether the layouts look like the same family.

A good result is a reason to investigate further and add the board to the DMI
allowlist deliberately. It is **not** a reason to bypass the guard.

## Factory colour profiles

Each panel's factory ICC profile is held on Uniwill's server,
`iccprofile.uniwill.com.tw`, looked up by panel and serial number over plain
HTTP — the only way that server answers, and what the Windows app does
(`engine/display/colorprofile.py`).

The Windows app's Display -> Color Management -> "Restore" is nothing more
than that fetch. Decompiled (`GCUService.exe`, `ColorProfileInfo` /
`MySettingManager.DownloadProfile`), it asks for

    http://iccprofile.uniwill.com.tw/api/iccprofile/<PANEL>_<SERIAL>
    http://iccprofile.uniwill.com.tw/api/iccprofile/<PANEL>_<MAC>

with PANEL as Windows writes it in the monitor's HardwareID ("BOE0B87" for
the HYDROC-16's NE160QDM-NZA) and MAC as .NET's `PhysicalAddress.ToString()`.
A 404 is the app's "Serial number is not recognized"; it then calls
`WcsSetDefaultColorProfile`. The address is `panel_profile` in
`config/chassis/uniwill.yaml`.
