# OpenChassis — handoff

Linux hardware control for laptops, replacing the maker's Windows app. The
engine (`engine/`) knows no machine: each machine is data in `config/` plus a
class in `vendors/`, and the engine asks that class what it can do. Which
machines are described, and how far each is unlocked, is in the root
[`README.md`](../README.md#machines) and each brand's README under
`vendors/brands/`.

**State:**
- Features are unlocked one measured feature at a time, per machine.
- Machines are described declaratively: [`docs/declarative-vendors.md`](declarative-vendors.md).
  What's left of that work is its "Still open" section.

**License:** MIT, apart from the GPL carve-out below. There is a browser UI and a
GTK4 desktop app, both on one privileged Python daemon.

---

## Orient yourself in two minutes

```bash
uv venv --system-site-packages        # once; PyGObject (gi) comes from the system
uv run python -m unittest discover -s tests -t .
make check                            # verify prerequisites, change nothing
make install                          # asks for sudo; system Python, distro packages, never the venv
sudo python3 -m engine.cli doctor     # every prerequisite, with fixes
```

Read in this order:
1. **`README.md`**, for what a user sees.
2. **`DESIGN.md`**, for the rules the engine follows; then the README of your
   machine's chassis (`vendors/chassis/<chassis>/`) and brand
   (`vendors/brands/<brand>/`) for what is known about that hardware.
3. **[`docs/declarative-vendors.md`](declarative-vendors.md)**, for how a machine is described.
4. **`config/`**, for what each register means on each machine.
5. This file.
6. The code.

Per-machine research records are in `tools/diagnostics/<machine>/`, each with
its findings summarised there.

---

## The three things that matter most

Everything else can be worked out from the code or the docs. These cannot. The
hardware-specific ones — how a chassis's EC is reached, and the corrections that
cost the most to learn — live in that chassis's README under `vendors/chassis/`.

### 1. Almost nothing persists — that is why a daemon exists

Firmware settings — charging profile, power limits, lighting — commonly live in
volatile RAM and revert on **every power cycle**; which ones do is listed per
chassis. `openchassis-server` re-applies them at boot and after every resume, the
job the maker's Windows service does there.

Useful safety consequence: **a full power cycle always restores factory
defaults.** Nothing this app writes can be permanently wedged.

**Corrected 2026-09-30:** the claim "no code path here has ever written flash"
was wrong. Byte 7 of the `08h`/`14h`/`1Ah` HID packets is `save`, and `save=1`
writes the device's flash -- the Windows app's own layout, read off the service.
`lb_off()` sent `1A 00 00 00 00 00 00 01` on **every** light-bar off, and the
probe scripts' "commit" sent `1A 00 01 04 00 00 00 01`, which additionally
saved a 4-unit idle timeout. Harmless in effect but a flash write per call,
and a saved idle timeout is the first thing to suspect if a bar or keyboard
ever goes dark by itself.

All of them now send `save=0`, and `tests/machines/test_no_flash_writes.py` keeps it
that way. Deliberate "save to onboard flash" from the keyboard UI is the one
place `save=1` belongs.

### 2. Intent and state are different things

The profile is *intent*; the hardware is *state*. Drift = hardware changed
underneath you. A user changing a control is **new intent** and must be written
to the profile too — `/api/apply` takes `persist`: true for control changes,
**false for Re-apply**.

When drift reports something, that is drift **working**. Twice now it has been
read as the bug rather than the diagnosis.

### 3. Resolve by identity, never by index

| Surface | Resolve by |
|---|---|
| Light bar | hidraw whose `uevent` contains its USB ids (`peripherals.lightbar`), e.g. `0000048D:00007001` |
| Keyboard | its USB ids (`peripherals.keyboard.usb`), e.g. `048d:600b`, which is in **no** released `ite8291r3-ctl` |
| Fans/temps | hwmon whose `name` is the platform driver's |
| Profile button | input device named by the platform driver |
| Cooling dock | BLE name containing the family's `dock.ble.name` |

A hardcoded `/dev/hidraw1` or `event26` is the likeliest cause of any "works
sometimes" bug.

---

## Layout

```
engine/            the engine: knows no machine, asks vendors/ for capabilities
  cli/             the command line on Typer: doctor, status, apply ...
  server/          loopback HTTP API (FastAPI), and serves web
  core/            which machine this is, the settings surface (hardware.py)
  performance/     the firmware's own modes, presets, the profile button
  fans/            fan curves: checks, profiles per cooling, the service for them
  gpu/ battery/    one package per feature the user sees ...
  lighting/ keyboard/ display/ dock/
  security/        the API token and trusted paths
  support/         dependency probes, kernel module checks
web/               the page: Svelte + TypeScript in src/, built to dist/ (make web)
                   and served at /; client/ (TypeScript, generated). See web/README.md
desktop/           GTK4 + WebKitGTK window (python -m desktop), tray/, shell
                   plugins/; client/ (Python, generated)
api/               openapi.json and the generator for both clients (make clients)
vendors/           the loader (config/ -> a class per variant), protocols,
                   generic/ transports, components/ (parts many makers fit),
                   chassis/<chassis>/, brands/<brand>/
config/            schemas and machine data, YAML (see config/brands/README.md)
docs/              DESIGN · HANDOFF (this file) · CHANGELOG · design documents
install/           make check / install / repair, per distribution; systemd/ units
tools/             standalone diagnostics; all of tools/*.py ships in the bundle
  diagnostics/     per-machine research records; nothing here ships
tests/             machines/ · engine/ · ui/ · tools/ · install/  (see tests/README.md)
patches/           what the kernel driver build adds to the stock source:
                   the hook and one file per machine — GPL-2.0-or-later,
                   do NOT copy out (docs/declarative-vendors.md)
```

Probes are described in [`tools/README.md`](../tools/README.md). Scripts that write
the EC directly are machine-specific and refuse any other machine.

**Optional matugen palette.** `desktop/plugins/matugen/openchassis.css` is a
template; `make install` registers it in the user's `~/.config/matugen/config.toml`
when matugen or DankMaterialShell is there. matugen renders it to
`~/.config/openchassis/palette.css` and `desktop/window/palette.py` injects it
into the WebView, re-injecting when the file changes so a wallpaper switch lands
without a restart. Absent, the built-in palette stands and nothing degrades.

Three things worth knowing before touching it. It is **desktop-only on purpose**:
the app runs as the user, so `$HOME` resolves correctly there — the daemon runs
as root under systemd and must never read that path (DESIGN.md §4.4). **Status colours are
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
kernel's GPL platform driver). The boundary is one-way: MIT code may go
into the GPL tree, but nothing comes out of `patches/` into `engine/`,
`install/` or `vendors/`.
`ite8291r3-ctl` and `acpi_call` are GPL-2.0. They are installed separately, not
redistributed.

Vendor data from the Windows app does **not** become MIT by being copied. Use it
as a reference and derive our own values.

---

## Traps

**dGPU-only mode garbles our own window — `desktop/window/gpu.py`,
`webkit_env()`.** WebKitGTK hands frames between its processes as DMA-BUFs, and
that sharing is broken on NVIDIA: the window renders correctly, then minutes
later becomes horizontal streaks of stale video memory with visible vertical
seams, frozen, until it is closed and reopened. In Dynamic mode the integrated GPU
does this work and it never appears. Selecting **dGPU only** removes the iGPU
from the PCI bus, leaving `renderD128` on `nvidia` as the only render node — so
a setting we ship breaks the app that ships it. The window now sets
`WEBKIT_DISABLE_DMABUF_RENDERER=1` for itself when NVIDIA is the only render
node, and leaves hybrid machines on the fast path. Diagnose it with
`udevadm info --query=property --name=/dev/dri/renderD128 | grep ID_PATH` and
`grep DRIVER /sys/class/drm/renderD128/device/uevent`. Note the shape of the
corruption before blaming the page: streaks with seams are a buffer-sharing
artifact, not anything the UI drew.

**Kernel updates break the module — mitigated by DKMS.** A stale hand-installed
copy in `/lib/modules/<ver>/updates/` *shadows* DKMS's `updates/dkms/`;
The installer (`install/install.py`) purges those. Symptom is "hwmon is down", not "module rejected".

**Never unload the module without checking there is a file to load back —
`engine/support/kmod.py`.** A rolling-distro kernel upgrade replaces
`/lib/modules/<version>` while the old kernel is still running. Everything keeps
working, because the modules are resident; but there is nothing on disk to load,
and DKMS has built for the kernel you will boot **next**. `modprobe -r` then
succeeds where `modprobe` cannot, leaving no driver — and, on a chassis whose driver owns the EC's
host-control bit, that bit clear (e.g. [Uniwill's `0x0741`](../vendors/chassis/uniwill/README.md)) — until a reboot — irreversible, from a button labelled Repair. This is
*not* the shadowing trap above: there DKMS is the mitigation, here DKMS is
exactly what does not help. `safe_to_reload()` gates both unload sites
(`install/repair.py`, behind `make repair` and the UI's Repair), `doctor` reports it as **kernel
module tree**, and the reload Repair is withdrawn while it is true.

Note also that `dkms status` is per-kernel, so during that window it lists the
next kernel and not the running one. Reading that as "not DKMS-managed" and
recommending a rebuild is confident wrong advice (DESIGN.md §4.3); `diagnose()` special-
cases it.

**Anything resolved from `$HOME`, `$USER`, `$SUDO_USER` or `$XDG_*` is
launcher-dependent.** `ite8291r3-ctl` lives in a user pipx venv; under `sudo` it
resolves, under systemd it does not. Adding a second way to start a daemon adds
a second environment for every path lookup in it. DESIGN.md §4.4.

**Never ask "can I import X" — ask `engine.support.deps`.** This trap has landed three
times: `ite8291r3-ctl` under `pkexec`, `bleak` under systemd, and `install.sh`
telling a tester to `pip install bleak` without `sudo`, which lands in
`~/.local` where the root server cannot see it. The server runs as **root under
systemd**, so an import in the calling shell answers a different question.
`engine/support/deps.py` is the only correct answer: it probes in a subprocess that
reproduces the daemon's environment (root, `HOME=/root`, no inherited
`PYTHONPATH`), returns **three** values — ok / missing / *unknown when the
caller is not root* — and owns the install advice so no two surfaces can print
different remedies. The installer, `doctor` and `lppd` all go through it.

    python3 -m engine.support.deps check bleak     # 0 = ok, 1 = missing, 2 = unknown

Adding a dependency means adding a `Dep` there, not an `import` in a check.

**An unprivileged check is UNKNOWN, not FAILED.** The desktop app runs as the
user, the daemon as root. `diagnose()` marks root-requiring checks `needs_root`
and returns them `unknown` when the caller is not root. Reporting them as
failures told a user their keyboard library was missing when it was installed
and working. DESIGN.md §4.3.

**`ite8291r3-ctl` changed its API between 0.3 and 0.4** (`usb_channel` removed,
`get()` re-signatured). `_ite_handle` picks by capability probe. `0x600B` is in
no released version's `PRODUCT_IDS`, so `engine/lighting/keyboard.py` opens the
keyboard by the ids in config/ (`peripherals.keyboard.usb`), never the library's list.

**A cached BLE address is not a reachable device.** `bluetoothctl devices` keeps
entries long after a peripheral goes silent. The cooling dock stops advertising once
connected-then-dropped, so `bleak` can never rediscover it — attach via BlueZ's
existing D-Bus object instead.

**Renaming a setting key produces permanent phantom drift.** A saved profile
is read as it is, with no upgrade step, so the old key stays and the new one
is never set. Don't rename a key; never alias one in `read_state`.

**Only zero-current battery voltage readings are meaningful.** Under charge,
`voltage_now` reports the charger's applied voltage.

---

## How to work on this

**Check published sources before probing. This has now paid off four times** —
the light bar's protocol was in tuxedo-drivers `ite_8291_lb.c`, the TDP latch was
in tuxedo-drivers, the cooling dock's protocol was in LibreLPP, and bleak's own source
explained a reconnect failure that three rounds of guessing did not. Sources
worth checking first: the chassis's kernel platform driver at the running
kernel's tag (**the driver we build — read the headers**; each chassis README
names it), its out-of-tree relatives (`tuxedo-drivers`, `qc71_laptop`),
OpenRGB, the machine's DSDT, and the Windows app's own config and strings (use
`strings -el` — .NET stores UTF-16).


**Suspect the instrument before the hardware.** In one session: an EC register's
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
coverage: the half-scale PL4 quantiser, the
dock's pump codes that are deliberately *not* in speed order, presets staying
applicable (an odd PL4 can never be matched after it is applied), and the two
rules that were learned the hard way — an unprivileged dependency check is
UNKNOWN and never FAILED, and a module is never unloaded without a file to load
back.

Every test was verified by mutation: break the behaviour it claims to protect
and it fails. A test that cannot fail is decoration. One trap when doing that
yourself — restoring a source file can leave stale `__pycache__` that shadows it,
so the suite goes on testing the mutated code. Run `python3 -B` and clear
`__pycache__`, or you will debug the harness instead of the code.

**Write the corrections down.** DESIGN.md and the chassis READMEs carry several entries that say "this
was wrong and here is why". They are worth more than the entries that were right
first time.
