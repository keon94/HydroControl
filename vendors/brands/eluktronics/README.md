# Eluktronics

Eluktronics machines on the Uniwill chassis
([`vendors/chassis/uniwill/README.md`](../../chassis/uniwill/README.md)).
The data is in `config/brands/eluktronics.yaml`; the class for each variant is
in this package.

| Machine | Status |
|---|---|
| **HYDROC-16 G2** (Ryzen 9 9955HX3D / RTX 5090) | Developed on. Partly supported: each EC control is unlocked only after it has been measured on this machine. Needs kernel 7.3 or later. |
| **HYDROC-16 G1** (i9-14900HX / RTX 4090) | The original target. Nobody working on the project has one any more, so its support is retired: its data stays in `config/` without a `base_firmware`, and the daemon refuses it. Its research record is in [`tools/diagnostics/hydroc16_g1/`](../../../tools/diagnostics/hydroc16_g1/README.md). |

## What works

### On the HYDROC-16 G2

Measured on the machine:
- **Performance modes.** Beast · Balanced · Office are the firmware's own modes,
  set with one EC write. They hold 145 / 85 / 45 W sustained.
- **Graphics mode.** Hybrid · dGPU only, applied at the next reboot. The BIOS
  offers only these two, so the app never writes iGPU-only.
- **Read-only.** Temperatures, fans, battery health and every other EC value.
- **Through the kernel driver.** Fn lock, Super key, AC auto-boot and the
  charging mode. What each charging mode does on the G2 has not been measured.

Not yet on the G2: CPU power limits (AMD's limits sit behind the SMU), fan
curves, fan boost and the GPU cTGP offset. HydroControl refuses every EC write
except the performance mode until each of these is measured. The keyboard and chin bar
use the same controllers as on the G1 (`048d:600b`, `048d:7001`).

### On the HYDROC-16 G1 (retired)

What the code did on the G1 before its support was retired:

| | |
|---|---|
| **Fans & temperatures** | live readings, CPU and GPU, with duty cycle |
| **CPU power limits** | PL1 / PL2 / PL4, verified accurate to the watt |
| **Performance presets** | Office · Balanced · Performance, cycled by the profile button |
| **GPU cTGP offset** | watts on top of base TGP |
| **Battery charging modes** | Stationary · Balanced · Long Haul |
| **Keyboard RGB** | 9 effects, per-key colour across all 101 keys, save to onboard flash |
| **Chin bar** | static, breathing, wave, clash, catchup — colour and speed where the effect supports it, restored at boot |
| **LPP cooling dock** | fan duty and pump mode over Bluetooth LE, re-applied on reconnect — verified |
| **Fan curves** | your own curve driven by the EC's own tables — CPU and GPU independently, with hysteresis |
| **Graphics mode** | Dynamic · dGPU only · iGPU only — a real firmware switch, applied at the next reboot |
| **Platform toggles** | Fn lock, Super key, touchpad hotkey, AC auto-boot, USB powershare |
| **Factory colour profile** | your panel's own factory calibration, fetched as Control Center does and applied through hyprmoncfg — see [the README](../../../README.md#factory-colour-profile) |
| **Display colour modes** | Standard · Gaming · Video · Read · Custom, on top of the factory calibration — see [the README](../../../README.md#display-colour-modes) |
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

**CPU power sliders greyed out.** On a G2, they are not unlocked yet (see [What works](#on-the-hydroc-16-g2)).
On a G1, custom profile mode isn't armed. Toggle it at the top of **Performance** — EC
register `0x0727` bit 6. Without it, power-limit writes are accepted and
silently ignored by the firmware. The profile LED beside the power button turns
white when it's on.

## Traps

**G1: iGPU-only can leave a machine with no desktop, recoverable only from the
BIOS -- `hydroc/gpu/mode.py`, `preflight()`.** Reported 2026-09-10 on a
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
