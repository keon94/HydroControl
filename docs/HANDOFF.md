# HydroControl — handoff

Linux control for Eluktronics laptops on the Uniwill (Tongfang) chassis,
replacing the Windows Control Center. It started on the **HYDROC-16 G1** (Intel,
EC project ID `0x19`) and is now developed on the **HYDROC-16 G2** (Ryzen 9
9955HX3D + RTX 5090, project ID `0x1A`). Nobody working on it has a G1 any more.

**State:**
- The G2 is identified. Its EC is read-only except the performance mode
  (`0x0751`), and its GPU mode switches through the UEFI variable.
- The rest is being unlocked one measured feature at a time.
- The code is moving to a declarative design: [`docs/declarative-vendors.md`](declarative-vendors.md).
  Step 2 (schemas, loader, config) is done.

**License:** MIT, apart from the GPL carve-out below. There is a browser UI and a
GTK4 desktop app, both on one privileged Python daemon.

---

## Orient yourself in two minutes

```bash
uv venv --system-site-packages        # once; PyGObject (gi) comes from the system
uv run python -m unittest discover -s tests -t .
make check                            # verify prerequisites, change nothing
make install                          # asks for sudo; system Python, distro packages, never the venv
sudo python3 -m hydroc.cli doctor     # every prerequisite, with fixes
```

Read in this order:
1. **`README.md`**, for what a user sees.
2. **`DESIGN.md`**, for the rules of the chassis.
3. **[`docs/declarative-vendors.md`](declarative-vendors.md)**, for where the code is going.
4. **`config/`**, for what each register means on each machine.
5. This file.
6. The code.

The G1's research record is in [`tools/diagnostics/hydroc16_g1/`](../tools/diagnostics/hydroc16_g1/README.md).
Its findings are summarised in `FINDINGS.md` there.

---

## The six things that matter most

Everything else can be worked out from the code or the docs. These cannot. There
used to be seven; the seventh, the G1's CPU power-limit quirks, is now in `FINDINGS.md`.

### 1. `0x0741` bit 0 is the master switch, and it sits ABOVE the TDP latch

`ENABLE_MANUAL_CTRL`. `uniwill-acpi.c` sets it in `uniwill_ec_init()` and
**clears it when the module unloads**. With it clear:

* `0x0727` bit 6 still reads **armed**
* power-limit writes are still **accepted**, and `write_verify` still **passes**
* and the EC ignores all of it and runs its own 75/75/250 defaults

Every indicator this project has says healthy. Anything that unloads the module
clears it — `make install` or `make repair`, a DKMS rebuild, a stray `modprobe -r`. The
fix is reloading the driver, which `doctor` now checks for and offers as a
**Repair**. See DESIGN.md §4.1, which also has the G2 measurement: the bit means
the same there. This cost a whole session and produced a handoff
blaming the wrong register.

### 2. The EC has two windows and only one is writable

Both reached through `\_SB.INOU.ECRR` / `ECRW` (MMIO at `0xFE410000` on the G1 and `0xFED50000` on the G2; the code never needs the base), via
`acpi_call`.

| Window | Purpose |
|---|---|
| `0x07xx` | **settings** — the write side |
| `0x04xx` (ECXP, base + 0x400) | **live readback** — writes accepted and silently discarded |

`ECRW` reports success for writes that do nothing. Every write is read back —
`hydroc/ec.py::write_verify`.

**But `write_verify` proves a register *took* a value, not that it *survived*.**
It reads back after 50 ms; the EC can zero a register later on its own schedule
and the check will have already passed. Drift detection is what catches that.

### 3. The EC needs 6 ms between accesses

`uniwill-acpi.c` sleeps `usleep_range(6000, 12000)` after every `ECRR`/`ECRW`
because the OEM software does. `EC._call` enforces it class-wide. Going faster
has stopped the fans. Bulk scans are still the hazard: 512 reads is 3 s of solid
EC traffic, a full dump 25 s — never under load. See DESIGN.md §4.2.

### 4. Almost nothing persists — that is why a daemon exists

On the G1, the charging profile (`0x07A6`), the `0x0727` latch, the power limits and
the chin bar all live in volatile RAM and revert on **every power cycle**.
`hydroc-apply.service` and `hydroc-resume.service` are our `UniwillService`.

Useful safety consequence: **a full power cycle always restores factory
defaults.** Nothing this app writes can be permanently wedged.

**Corrected 2026-09-30:** the claim "no code path here has ever written flash"
was wrong. Byte 7 of the `08h`/`14h`/`1Ah` HID packets is `save`, and `save=1`
writes the device's flash -- Control Center's own layout, read off the service.
`lb_off()` sent `1A 00 00 00 00 00 00 01` on **every** chin-bar off, and the
probe scripts' "commit" sent `1A 00 01 04 00 00 00 01`, which additionally
saved a 4-unit idle timeout. Harmless in effect but a flash write per call,
and a saved idle timeout is the first thing to suspect if a bar or keyboard
ever goes dark by itself.

All of them now send `save=0`, and `tests/machines/test_no_flash_writes.py` keeps it
that way. Deliberate "save to onboard flash" from the keyboard UI is the one
place `save=1` belongs.

### 5. Intent and state are different things

The profile is *intent*; the hardware is *state*. Drift = hardware changed
underneath you. A user changing a control is **new intent** and must be written
to the profile too — `/api/apply` takes `persist`: true for control changes,
**false for Re-apply**.

When drift reports something, that is drift **working**. Twice now it has been
read as the bug rather than the diagnosis.

### 6. Resolve by identity, never by index

| Surface | Resolve by |
|---|---|
| Chin bar | hidraw whose `uevent` contains `0000048D:00007001` |
| Keyboard | USB VID/PID `048d:600b` (in **no** released `ite8291r3-ctl`) |
| Fans/temps | hwmon whose `name` reads `uniwill` |
| Profile button | input device named `Uniwill WMI hotkeys` |
| LPP dock | BLE name contains `CoolingSystem` |

A hardcoded `/dev/hidraw1` or `event26` is the likeliest cause of any "works
sometimes" bug.

---

## Layout

```
hydroc/            the application (daemon, CLI, desktop app, UI)
  model.py         which machine this is; what it may operate and write
  ec.py            EC access: 6 ms pacing, verified writes, model write guard
  hardware.py      settings surface: read_state / normalize / apply / drift
  nativemode.py    the firmware's own performance modes (G2: one 0x0751 write)
  gpumode.py       the GPU mode as a UEFI variable, per model
  ...              rgb, fancurve, presets, hotkeys, lpp/lppd, powersaver, ...
  server.py        loopback HTTP API and the UI's server
  desktop.py       GTK4 + WebKitGTK window
  ui/index.html    the app; no build step
  systemd/         apply · resume · server · lpp · display units
vendors/           the loader (config/ → a class per variant), the Uniwill EC
                   transport, UEFI variables, and the G2's class
config/            schemas and machine data, YAML (see config/brands/README.md)
docs/              DESIGN · HANDOFF (this file) · CHANGELOG · design documents
install/           make check / install / repair, per distribution
tools/             standalone diagnostics; all of tools/*.py ships in the bundle
  diagnostics/     per-machine research records; nothing here ships
tests/             machines/ · engine/ · ui/ · tools/ · install/  (see tests/README.md)
patches/           what the kernel driver build adds to the stock source:
                   the hook and one file per machine — GPL-2.0-or-later,
                   do NOT copy out (docs/declarative-vendors.md)
```

Probes are described in [`tools/README.md`](../tools/README.md). Scripts that write
the EC directly are G1-only and refuse anything else.

**Optional matugen palette.** `matugen/hydrocontrol.css` is a template; matugen
renders it to `~/.config/hydroc/palette.css` and `hydroc/desktop.py` injects it
into the WebView, re-injecting when the file changes so a wallpaper switch lands
without a restart. Absent, the built-in palette stands and nothing degrades.

Three things worth knowing before touching it. It is **desktop-only on purpose**:
the app runs as the user, so `$HOME` resolves correctly there — the daemon runs
as root under systemd and must never read that path (§4.4). **Status colours are
never generated** — `--color-warn`, `--color-danger`, `--color-info` stay fixed,
because a wallpaper must not decide what "danger" looks like on a panel whose
controls can overheat a machine. And **Material You's dark-mode roles run
opposite to the app's naming**: `primary_container` is dark while
`on_primary_container` is light, so mapping by name rather than by lightness
inverts the ramp and renders every light accent tint nearly black. Map by
lightness, and render the template before believing it.

---

## Licensing

**MIT**, except `patches/`, which is **GPL-2.0-or-later** (compiled into the
kernel's GPL `uniwill-laptop` driver). The boundary is one-way: MIT code may go
into the GPL tree, but nothing comes out of `patches/` into `hydroc/`,
`install/` or `vendors/`.
`ite8291r3-ctl` and `acpi_call` are GPL-2.0. They are installed separately, not
redistributed.

Vendor data from the Windows app does **not** become MIT by being copied. Use it
as a reference and derive our own values.

---

## Traps

**G1: iGPU-only can leave a machine with no desktop, recoverable only from the
BIOS -- `hydroc/gpumode.py`, `preflight()`.** Reported 2026-09-10 on a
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
there (`gpumode` marks it not writable).

The check that is not a heuristic, on the G1: **from dGPU-only, the iGPU is not on the PCI
bus at all** -- `lspci` shows no Intel display controller -- so nothing can
confirm it works before the reboot that depends on it. Route users through
Dynamic first.

Ordering in `set_mode()` matters and is pinned by a test: structural refusals
("the two variables disagree") come *before* the risk gate, so a genuinely broken
variable pair is never masked by a boot warning.

**dGPU-only mode garbles our own window — `hydroc/desktop.py`,
`webkit_env()`.** WebKitGTK hands frames between its processes as DMA-BUFs, and
that sharing is broken on NVIDIA: the window renders correctly, then minutes
later becomes horizontal streaks of stale video memory with visible vertical
seams, frozen, until it is closed and reopened. In Dynamic mode the Intel iGPU
does this work and it never appears. Selecting **dGPU only** removes the iGPU
from the PCI bus, leaving `renderD128` on `nvidia` as the only render node — so
a setting we ship breaks the app that ships it. The window now sets
`WEBKIT_DISABLE_DMABUF_RENDERER=1` for itself when NVIDIA is the only render
node, and leaves hybrid machines on the fast path. Diagnose it with
`udevadm info --query=property --name=/dev/dri/renderD128 | grep ID_PATH` and
`grep DRIVER /sys/class/drm/renderD128/device/uevent`. Note the shape of the
corruption before blaming the page: streaks with seams are a buffer-sharing
artifact, not anything the UI drew.

**The driver's DMI table is not the whole story.** The installer refuses to run
off a HYDROC-16, deliberately. `tools/compat_probe.py` gathers evidence about a
sibling chassis read-only; a good result justifies adding a board to the
allowlist, never bypassing the guard.

**Kernel updates break the module — mitigated by DKMS.** A stale hand-installed
copy in `/lib/modules/<ver>/updates/` *shadows* DKMS's `updates/dkms/`;
The installer (`install/install.py`) purges those. Symptom is "hwmon is down", not "module rejected".

**Never unload the module without checking there is a file to load back —
`hydroc/kmod.py`.** A rolling-distro kernel upgrade replaces
`/lib/modules/<version>` while the old kernel is still running. Everything keeps
working, because the modules are resident; but there is nothing on disk to load,
and DKMS has built for the kernel you will boot **next**. `modprobe -r` then
succeeds where `modprobe` cannot, leaving no driver and `0x0741` bit 0 clear
(§4.1) until a reboot — irreversible, from a button labelled Repair. This is
*not* the shadowing trap above: there DKMS is the mitigation, here DKMS is
exactly what does not help. `safe_to_reload()` gates both unload sites
(`install/repair.py`, behind `make repair` and the UI's Repair), `doctor` reports it as **kernel
module tree**, and the reload Repair is withdrawn while it is true.

Note also that `dkms status` is per-kernel, so during that window it lists the
next kernel and not the running one. Reading that as "not DKMS-managed" and
recommending a rebuild is confident wrong advice (§4.3); `diagnose()` special-
cases it.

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

**Anything resolved from `$HOME`, `$USER`, `$SUDO_USER` or `$XDG_*` is
launcher-dependent.** `ite8291r3-ctl` lives in a user pipx venv; under `sudo` it
resolves, under systemd it does not. Adding a second way to start a daemon adds
a second environment for every path lookup in it. DESIGN.md §4.4.

**Never ask "can I import X" — ask `hydroc.deps`.** This trap has landed three
times: `ite8291r3-ctl` under `pkexec`, `bleak` under systemd, and `install.sh`
telling a tester to `pip install bleak` without `sudo`, which lands in
`~/.local` where the root sidecar cannot see it. The daemons run as **root under
systemd**, so an import in the calling shell answers a different question.
`hydroc/deps.py` is the only correct answer: it probes in a subprocess that
reproduces the daemon's environment (root, `HOME=/root`, no inherited
`PYTHONPATH`), returns **three** values — ok / missing / *unknown when the
caller is not root* — and owns the install advice so no two surfaces can print
different remedies. The installer, `doctor` and `lppd` all go through it.

    python3 -m hydroc.deps check bleak     # 0 = ok, 1 = missing, 2 = unknown

Adding a dependency means adding a `Dep` there, not an `import` in a check.

**An unprivileged check is UNKNOWN, not FAILED.** The desktop app runs as the
user, the daemon as root. `diagnose()` marks root-requiring checks `needs_root`
and returns them `unknown` when the caller is not root. Reporting them as
failures told a user their keyboard library was missing when it was installed
and working. DESIGN.md §4.3.

**`ite8291r3-ctl` changed its API between 0.3 and 0.4** (`usb_channel` removed,
`get()` re-signatured). `_ite_handle` picks by capability probe. `0x600B` is in
no released version's `PRODUCT_IDS`, so `hydroc/ite.py` owns its own list.

**A cached BLE address is not a reachable device.** `bluetoothctl devices` keeps
entries long after a peripheral goes silent. The LPP dock stops advertising once
connected-then-dropped, so `bleak` can never rediscover it — attach via BlueZ's
existing D-Bus object instead.

**G1: the EC lightbar registers are inert** (`0x0748`–`0x074B`). The chin bar is ITE
8233 over hidraw, full stop.

**Renaming a setting key produces permanent phantom drift.** Add renames to
`LEGACY_KEYS`; never alias them in `read_state`.

**Only zero-current battery voltage readings are meaningful.** Under charge,
`voltage_now` reports the charger's applied voltage.

---

## How to work on this

**Check published sources before probing. This has now paid off four times** —
the chin bar protocol was in tuxedo-drivers `ite_8291_lb.c`, the TDP latch was
in tuxedo-drivers, the LPP protocol was in LibreLPP, and bleak's own source
explained a reconnect failure that three rounds of guessing did not. Sources
worth checking first: the kernel's `drivers/platform/x86/uniwill/uniwill-acpi.c`
at the running kernel's tag (**the driver we build — read the headers**),
`tuxedo-drivers`, `qc71_laptop`, OpenRGB, the
G1 DSDT in `tools/diagnostics/hydroc16_g1/dsdt.dsl`, and the Windows app's own
config and strings (use `strings -el` — .NET stores UTF-16).


**Suspect the instrument before the hardware.** In one session: `0x07A5`
"arbitration" that was EC-busy from our own polling, an "EC override" that was
a write never landing, a fan stall caused by our reads, a "missing library" that
was a permission error, and a "cached address" that was not a reachable device.
Every one looked like a hardware finding. When something surprising happens, the
measurement apparatus is the first suspect, not the last.

**Verify hardware claims empirically, and say what was actually observed.**
"Connect succeeded and a log line printed" is not "the dock responded". The
transport is write-without-response; only a fan you can hear settles it.

**Change one thing at a time.** A fix and a workaround applied together taught
us nothing about which mattered — the `sw`-sent-twice theory is still unproven
because the UI's Apply button changed in the same step.

**Run the tests before and after.** Stdlib `unittest`, no hardware access; PyYAML
and jsonschema come from `uv.lock`:

```bash
uv run python -m unittest discover -s tests -t .
```

They pin the things that have already caused real bugs rather than chasing
coverage: the half-scale PL4 quantiser, renamed keys becoming phantom drift, the
LPP pump codes that are deliberately *not* in speed order, presets staying
applicable (an odd PL4 can never be matched after it is applied), and the two
rules that were learned the hard way — an unprivileged dependency check is
UNKNOWN and never FAILED, and a module is never unloaded without a file to load
back.

Every test was verified by mutation: break the behaviour it claims to protect
and it fails. A test that cannot fail is decoration. One trap when doing that
yourself — restoring a source file can leave stale `__pycache__` that shadows it,
so the suite goes on testing the mutated code. Run `python3 -B` and clear
`__pycache__`, or you will debug the harness instead of the code.

**Write the corrections down.** DESIGN.md carries several entries that say "this
was wrong and here is why". They are worth more than the entries that were right
first time.
