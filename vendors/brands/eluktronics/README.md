# Eluktronics

Eluktronics machines on the Uniwill chassis
([`vendors/chassis/uniwill/README.md`](../../chassis/uniwill/README.md)).
The data is in `config/brands/eluktronics.yaml`; the class for each variant is
in this package.

| Machine | Status |
|---|---|
| **HYDROC-16 G2** (Ryzen 9 9955HX3D / RTX 5090) | Developed on. Partly supported: each EC control is unlocked only after it has been measured on this machine. Needs kernel 7.3 or later. |
| **HYDROC-16 G1** (i9-14900HX / RTX 4090) | The original target. Supported, but **untested**: nobody working on the project has one any more. Its data in `config/` was measured on one; its class (`hydroc16/g1.py`) does what the old G1 code did, on today's parts, and hasn't been run on a G1. `config/` marks it `untested`, and the app shows a banner. Its research record is in [`tools/diagnostics/hydroc16_g1/`](../../../tools/diagnostics/hydroc16_g1/README.md). |

## What works

### On the HYDROC-16 G2

Measured on the machine:
- **Performance modes.** Beast · Balanced · Office are the firmware's own modes,
  set with one EC write. They hold 145 / 85 / 45 W sustained.
  They're the app's built-in presets: a preset of your own is one of them
  with your own CPU and GPU power.
- **Graphics mode.** Hybrid · dGPU only, applied at the next reboot. The BIOS
  offers only these two, so the app never writes iGPU-only.
- **Read-only.** Temperatures, fans, battery health and every other EC value.
- **Fan boost.** Both fans to full, bit 6 of the mode register. A mode
  change clears it; the app sets it again.
- **GPU power.** 95 W plus an offset of 0–55 W, set through the EC. The
  firmware's own limit is 175 W with Dynamic Boost, so taking it only ever
  holds the GPU lower. While it's taken, the EC's latch (`0x0727` bit 6)
  is set. The modes were measured with it clear: if one won't switch,
  hand the GPU's power back to the system.
- **CPU power.** Sustained 25–145 W and Short 25–160 W, through the AMD
  SMU. Each mode's own preset holds what its firmware does by itself:
  Office 45/45 W, Balanced 85/85 W, Beast 145/160 W. This
  needs the ryzen_smu kernel module
  (a DKMS package; it loads on its own once installed). The SMU's limits
  can't be read back, so they're sent again with every apply. Handing them
  back selects the mode again, through the next one, as the button would.
- **Read-only.** Temperatures, fans, battery health and every other EC value.
- **Through the kernel driver.** Fn lock, Super key, AC auto-boot and the
  charging mode. The charging modes are withheld: every one charges to full
  on the G2 (measured 2026-12-17); its firmware keeps the setting but
  doesn't act on it.
- **Fan curves.** The EC's split CPU and GPU tables
  (`vendors/chassis/uniwill/fantables.py`, from the variant's `fan_curve:`).
  They are followed only with the latch (`0x0727` bit 6) set; without it the
  GPU fan stopped. The latch is shared with GPU power, and neither releases
  it while the other holds it. Every mode keeps the tables in force
  (measured 2026-12-17).

The stock `uniwill-laptop` driver has no HYDROC-16 entry yet: both variants
rely on their files in `patches/brands/eluktronics/`.
OpenChassis refuses every EC write it hasn't measured. The keyboard and lightbar
use the same controllers as on the G1 (`048d:600b`, `048d:7001`).

### On the HYDROC-16 G1 (untested)

> **Warning.** Nothing below has been run on a G1 since the code was
> rewritten. It writes the same registers, in the same order, as the code
> that was measured there, but a G1 owner is the first to run it. If a
> control doesn't take, hand it back to the system (its switch on the
> Performance page), and report it.

What the class does on the G1, as the old code did:

- **Performance modes.** Office · Balanced · Beast. Each mode's own fan
  tables go in first, as Control Center does (Office stops the fans over
  empty ones), then the CPU's limits are handed back and the mode written.
- **CPU power.** PL1 / PL2 / PL4 in the EC, behind the custom latch
  (`0x0727` bit 6), which is armed afresh on each write. PL4 is at half
  scale where the EC says so, and set in 2 W steps there.
- **CPU temperature limit.** The TCC offset (`0x0786`), labelled
  "Throttle offset", 1–63 °C below TjMax, read back from the CPU.
- **GPU power.** 0–25 W on top of the base, through uniwill-laptop's
  `ctgp_offset` (the G1's driver file claims it).
- **Fan curves, fan boost, graphics mode** and everything the driver offers.

What the old code did on the G1, all measured there:

| | |
|---|---|
| **Fans & temperatures** | live readings, CPU and GPU, with duty cycle |
| **CPU power limits** | PL1 / PL2 / PL4, verified accurate to the watt |
| **Performance presets** | Office · Balanced · Performance, cycled by the profile button |
| **GPU cTGP offset** | watts on top of base TGP |
| **Battery charging modes** | Stationary · Balanced · Long Haul |
| **Keyboard RGB** | 9 effects, per-key colour across all 101 keys, save to onboard flash |
| **Lightbar** | static, breathing, wave, clash, catchup — colour and speed where the effect supports it, restored at boot |
| **LPP cooling dock** | fan duty and pump mode over Bluetooth LE, re-applied on reconnect — verified |
| **Fan curves** | your own curve driven by the EC's own tables — CPU and GPU independently, with hysteresis |
| **Graphics mode** | Dynamic · dGPU only · iGPU only — a real firmware switch, applied at the next reboot |
| **Platform toggles** | Fn lock, Super key, touchpad hotkey, AC auto-boot, USB powershare |
| **Factory colour profile** | your panel's own factory calibration, fetched as Control Center does and applied through hyprmoncfg — see [the guide](../../../docs/guide.md#factory-colour-profile) |
| **Lock keys** | Num Lock and Caps Lock on the built-in keyboard: set now, restored at boot, resume and login |

**Not yet:** battery calibration, display refresh-rate switching and the cooling
dock's auto mode, all of which the Windows app has. Also not yet: switching to
iGPU-only *without* a reboot — the firmware path always needs one, but there is
an ACPI method that ejects the dGPU at runtime that nothing here uses.

On the G1, the profile button beside the power key cycles the presets, but
only when the BIOS has it set to performance modes rather than fan profiles. It
works by listening for the key event the firmware emits. The G1's EC has no
performance modes of its own, so the presets are power-limit bundles and the
profile LED stays white throughout. See
[FINDINGS.md](../../../tools/diagnostics/hydroc16_g1/FINDINGS.md) §3.7.

## The LPP cooling dock

The Liquid Propulsion Package, the family's Bluetooth LE liquid cooler: its
frames, pump codes, fill routine, light and what was learned connecting to it
are in [`lpp.md`](lpp.md), beside its adapter (`lpp.py`). The lightbar is an
ITE 8233: [`vendors/components/ite8233.md`](../../components/ite8233.md).

**Using it.** With `bleak` importable by root (`sudo pacman -S python-bleak`,
`sudo dnf install python3-bleak`, then `sudo make install`), the server finds
the dock by its name and the page shows a **Cooling dock** section: fan and
pump curves, the dock's light (on the **Lighting** page: static, breathing,
rainbow and breathing rainbow, and on the LCT22002 also spiral, rotating
rainbow and fast colour wave), and the fill routine.

- **One owner.** [LibreLPP](https://github.com/Sebastian-Alexis/LibreLPP)
  can't hold the link at the same time. Disable it, don't just stop it, or
  the two race for the dock at every boot:
  `systemctl --user disable --now lpp-daemon`.
- **What's shown is what was sent.** The dock acknowledges no write, and
  forgets its settings when it loses power, so the server re-sends them on
  every connect. What it does report is its flow meter: "coolant flowing" or
  "no coolant flow" on the page, and each change in the journal
  (`journalctl -u openchassis-server | grep flow`).
- **Fill & bleed air.** After filling the reservoir or reconnecting the hoses,
  press **Start filling**: the pump pulses at full duty for about a minute,
  the fan at 50 %, then the curves take over again. If the dock keeps
  reporting no flow, check the reservoir and hoses: after about 30 s without
  flow it shuts itself off, lights flashing.
- **Not found?** It must be on and in range, and it stops advertising once it
  has been connected and left idle: power cycle it and the link finds it
  again. To connect to one address only, pin it under **Cooling dock →
  Advanced** (`bluetoothctl devices` lists it).

## GPU mode

**On the G2**, the mode is one byte in the `OemMagicVariable` UEFI variable,
unlocked through `OemMagicDoor`. The BIOS offers **Hybrid** and **dGPU only**,
and so does the app. In dGPU only, the Radeon iGPU stays on the PCI bus and the
panel moves to the RTX.

**On the G1**, the BIOS and the app both write the same two firmware variables.
Its three modes:

| Mode | What actually happens |
|---|---|
| **Dynamic** (default) | Both GPUs present. Panel on the Intel iGPU, the RTX renders and hands frames over. External outputs work. Best battery. |
| **dGPU only** | Panel routed to the RTX. **The Intel GPU disappears from the PCI bus entirely** — no PRIME, no Intel VAAPI, and the RTX drives your desktop at idle. External displays still work. Best latency and performance, worst battery. |
| **iGPU only** | RTX removed. **External displays stop working** — on this chassis they are wired to the discrete GPU. Longest battery life. |

**Where it lives on the G1.** The mode is a single byte, mirrored in two EFI variables, and
the BIOS applies it at POST:

| Mode | `UniWillVariable[0x62]` | `TpvSetup[0x01]` |
|---|---|---|
| iGPU only | `0x01` | `0x01` |
| dGPU only | `0x02` | `0x02` |
| Dynamic | `0x04` | `0x04` |

The mode is applied at POST, so a reboot is required however you set it,
including from Windows, where Control Center writes these same variables and
asks you to restart. The firmware does carry NVIDIA's display-switching table,
which a Windows tool can use for Advanced Optimus, but NVIDIA's Linux driver has
no live switching, so on Linux the reboot is the only way. See [FINDINGS.md](../../../tools/diagnostics/hydroc16_g1/FINDINGS.md) §7.7 for how this was
established (read-only, by diffing every EFI variable across the three modes).

## CPU power limits

**Power limits are bounded** (G1). PL1/PL2 are clamped to 15–125 W and PL4 to 250 W.
Below about 25 W the machine is usable but sluggish; the UI warns you.

**CPU power sliders greyed out.** On a G2, the card says why: usually the
ryzen_smu module isn't installed. On a G1, setting the limits arms the
custom latch (EC register `0x0727` bit 6) itself: without it, power-limit
writes are accepted and silently ignored by the firmware. The profile LED
beside the power button turns white while it's armed; handing the CPU back
to the system clears it.

## Keyboard white balance

`peripherals.keyboard.white_balance` in `config/brands/eluktronics/hydroc-16.yaml`
is applied when the UI asks for it (`correct`). Where the table came from, and
why it is used here when the Windows app doesn't use it for this keyboard:

The Windows app runs requested colours through WKDColor.cheatRGB_* before
sending them, for HIDKeyboard3-type panels. Read off the service:

    white   FF FF FF  ->  7D FF B9      pinkish uncorrected
    orange  FF A5 00  ->  FF 7D 00
    red     FF 00 00  ->  FF 00 00      unchanged, so no entry
    yellow  FF FF 00  ->  D2 FF ??      blue byte not recovered

It is an exact-match lookup, not a transform, and the entries disagree with
each other on purpose: white scales red to 0.49 while orange leaves red at
1.00. So it cannot be extrapolated -- these are hand-tuned per colour for
appearance, not a colorimetric correction. A colour that is not in the table
goes through untouched, which is what Windows does too.

Yellow is deliberately absent rather than guessed. Its blue byte was not
recovered from the service, and inventing one would make yellow wrong in a
new way while looking authoritative.

The lightbar is a different device type and gets NO correction -- raw RGB,
as we already send it. This applies to the keyboard only.

**Why it is on here, though windows does not do it.**

This panel is type 7: firmware 34.3.0.0 (Ver_High 0x22) with KBID at EC
0x073C = 0x18. `HID_Set_Color_14H` is a switch on `m_ITE_KB_Type`, and the
branches are:

    5, 6             cheatRGB_2ndME
    11, 12, 13, 14   cheatRGB_2p1ndME        MEZone_2p1ndSeries
    17, 18, 19, 20   cheatRGB_2p2ndME        MEZone_2p2ndSeries
    21, 22           cheatRGB_HIDKeyboard3   MEZone_3ndSeries    <- table below
    2, 3             cheatRGB_4Zone
    16 / 23 / 24     cheatRGB_HIDLightbar / _HIDLightbar2 / _HIDLightbar3
    25               none                                        (the lightbar)
    7, 8, 9, 10      none                    MEZone_3p1ndSeries

The constructor defines MEZone_3p1ndSeries = {7, 8, 9, 10} and the
dispatcher never tests it, so type 7 falls through to the default and goes
out raw. The Windows app does not correct this keyboard.

We do it anyway, because the two questions are different: what Windows
sends, and what looks white. Raw FF FF FF reads pink on this panel. Striped
A/B on the hardware -- rows of 7D FF B9 between rows of FF FF FF, same
request, same brightness -- the corrected rows are visibly less pink. So
Windows' white is pink here too; the Windows app simply does not fix it for
this type. The table does, and it is the vendor's own measured data.

**What it does not cover.**

Two entries. Only exact FF FF FF and FF A5 00 change; everything else goes
through untouched, so a near-white like F0 F0 F0 still reads pink. That is
a real gap and not one to paper over with a derived gain: white scales red
to 0.49, orange leaves red at 1.00, and the vendor leaves pure red alone
(FF 00 00 -> FF 00 00). Any single set of channel gains contradicts at
least one of those. These are hand-tuned per colour for appearance.

Yellow is deliberately absent rather than guessed -- its blue byte was not
recovered, and inventing one would make yellow wrong in a new way while
looking authoritative.

**Correction to an earlier note here.**

This comment used to say white "read purplish with it applied, which is
consistent with the wrong table", and defaulted the correction off on that
basis. It had never been applied: the UI sent no `correct` key, so
`payload.get("correct", False)` was the only path the request ever took.
The judgement was made on uncorrected output, which is the thing the table
fixes. The test ran afterwards and came out the other way.

An earlier note also had the service choosing between tables by LED vendor
(Liteon glossy / cloudy / CIE, Everlight), read from EC 0x073D, 0x0742 and
0x078E. Those fields are declared and never read anywhere in GCUService:
selection is `m_ITE_KB_Type` alone, and of the four bytes we dumped only
0x073C decides anything. tools/kb_identity.py reports it.

## Traps

**G1: iGPU-only can leave a machine with no desktop, recoverable only from the
BIOS -- `engine/gpu/mode.py`, `preflight()`.** Reported 2026-09-10 on a
LUKS-encrypted root: decryption succeeded, then no session started; switching to
dGPU in the BIOS fixed it. This is the worst failure the project can produce,
because we write the setting and the consequence lands one reboot later on a
black screen with no Linux to fix it from.

Found on the affected machine: `/etc/X11/xorg.conf` generated by **EnvyControl**
pinning `BusID "PCI:1:0:0"` -- an address with no device once the dGPU leaves the
bus -- plus `nvidia-drm.modeset=1` on the kernel command line and in
`/etc/modprobe.d/nvidia.conf`. The exact mechanism was not proven: doing so means
deliberately re-breaking a machine, and the plausible candidates (a wlroots
greeter finding no usable device, plymouth holding the VT after early KMS failed
against an initramfs built by `autodetect` for the *other* GPU) were not worth
that. What is certain is that the system was configured to expect a GPU the
firmware was about to remove.

`preflight()` now reports those pins before the write, `set_mode()` refuses
without `acknowledge_risks=True`, the CLI needs `--accept-risks`, and the UI puts
them behind a checkbox. It is advisory by design: heuristics over other people's
config files, and a false positive that gates a legitimate change teaches people
to click through the next one.

On the G2 the BIOS offers only Hybrid and dGPU, so iGPU-only is never written
there (its class marks it not writable).

The check that is not a heuristic, on the G1: **from dGPU-only, the iGPU is not on the PCI
bus at all** -- `lspci` shows no Intel display controller -- so nothing can
confirm it works before the reboot that depends on it. Route users through
Dynamic first.

Ordering in `set_mode()` matters and is pinned by a test: structural refusals
("the two variables disagree") come *before* the risk gate, so a genuinely broken
variable pair is never masked by a boot warning.
