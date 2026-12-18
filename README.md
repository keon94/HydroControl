# HydroControl

[![CI](https://github.com/keon94/HydroControl/actions/workflows/ci.yml/badge.svg)](https://github.com/keon94/HydroControl/actions/workflows/ci.yml)

Linux control for laptops whose maker ships only a Windows control centre:
performance modes, GPU mode, fans and temperatures, battery charging policy,
keyboard and chin bar RGB. It runs as a browser UI and a desktop app on one
small privileged daemon.

What a machine is lives apart from the application: its data in `config/`,
the code that drives it in `vendors/`
([docs/declarative-vendors.md](docs/declarative-vendors.md)). The daemon only
asks the machine what it can do, so each machine supports what its description
says, and nothing else is written.

## Machines

| Machine | Status | Details |
|---|---|---|
| **Eluktronics HYDROC-16 G2** | Developed on. Partly supported: each EC control is unlocked only after it has been measured on this machine. | [vendors/brands/eluktronics](vendors/brands/eluktronics/README.md) |
| **Eluktronics HYDROC-16 G1** | Retired: nobody working on the project has one. Its data stays in `config/`, and the daemon refuses it. | [vendors/brands/eluktronics](vendors/brands/eluktronics/README.md) |

Both are on the Uniwill chassis, described in
[vendors/chassis/uniwill](vendors/chassis/uniwill/README.md).

> **v0.9.11 — beta.** This writes to your laptop's embedded controller. Read
> [Safety](#safety) before you start. The installer refuses to run on a machine
> that isn't in `config/`, by design.

---

## What works

It depends on the machine: each machine's page above says what was measured on
it and what is still read-only. The app shows only what your machine supports,
and says why a control is missing.

**Not yet on any machine:** battery calibration, display refresh-rate
switching and the cooling dock's auto mode. Also not yet: switching to
iGPU-only *without* a reboot — the firmware path always needs one.

---

## Requirements

- A machine in `config/` (see [Machines](#machines)). The installer checks DMI
  and stops otherwise.
- A kernel new enough for your machine's driver (its page says which; 7.3 for
  the HYDROC-16 G2), with matching headers, `gcc`, `make`, `dkms`, `patch`, and
  the network when a kernel is installed (DKMS fetches the driver's source for it)
- `python3` ≥ 3.10
- `acpi_call` — how the daemon reaches the EC on the machines that need it
- `pipx` + `ite8291r3-ctl` — for keyboard RGB. `make check` flags it if
  missing; install it **globally** with `sudo pipx install --global ite8291r3-ctl`.
  The daemon runs as root and will not load a copy from your home. Versions **0.3 and 0.4**
  both work; `doctor` prints which one you have
- `bleak` — only if you own the **LPP cooling dock**. Optional; without it
  everything else works and the dock section simply does not appear

`make check` names what is missing in your distribution's terms. It knows
Arch and its derivatives (CachyOS, EndeavourOS, Manjaro), Fedora, and
openSUSE (untested); anything else gets generic names. For example, on
CachyOS / Arch:

```bash
paru -S base-devel dkms acpi_call-dkms python python-pipx linux-cachyos-headers
sudo pipx install --global ite8291r3-ctl
```

On Fedora, which does not package `acpi_call`:

```bash
sudo dnf install dkms gcc make kernel-devel-$(uname -r) python3 pipx
git clone https://github.com/nix-community/acpi_call.git
make -C acpi_call dkms.conf && sudo make -C acpi_call dkms-add dkms-build dkms-install
sudo pipx install --global ite8291r3-ctl
```

The installer needs systemd and a writable `/usr`: image-based systems
(Silverblue, Bazzite, NixOS) are refused before anything changes. With Secure
Boot on, enrol DKMS's signing key once (`make check` prints the command).

---

## Install

```bash
git clone <repo> HydroControl && cd HydroControl
make check      # verify prerequisites, change nothing
make install    # deploy to /opt and install (asks for sudo); again after a pull
make doctor     # later: check the install and the hardware (asks for sudo)
make repair     # fix what doctor finds broken
```

The logic lives in the `install/` package: `install.py` does what is the same
everywhere, and one module per distribution (`arch.py`, `fedora.py`,
`opensuse.py`, implementing `platform.py`) answers what is not.

Root never runs your checkout. `make install` first copies it to
`/opt/hydrocontrol` -- the files git tracks, owned by root and writable by
nobody else -- and installs that copy: the service, the launcher and the shell
plugins all run it. Anything that can write to your home could otherwise change
what root runs at the next restart. So an update is `git pull && make install`;
an edit in the checkout does nothing until then. A bundle (`make-bundle.sh`)
deploys the same way.

When your machine's kernel driver doesn't know the machine yet, the installer
sets up a DKMS package that, whenever a kernel is installed, fetches the stock
driver source for that kernel and builds it with the machine's entry from
`patches/` (nothing is built once the stock driver knows the machine). It sets
the driver to load at boot, and installs one systemd service, `hydroc-server`,
enabled at boot, that re-applies EC settings after every power cycle and resume
and serves the app.

Running `make install` again (after a `git pull`, say) deploys the new copy,
rebuilds the driver only when its package changed, and only for kernels that
don't have it yet, then updates the rest and restarts the daemon. `make install
REBUILD=1` rebuilds it anyway.

Where your desktop shell has them, it also adds the
[DankMaterialShell bar plugin](ui/app/plugins/dms/README.md) and the matugen
palette, for the user who ran `sudo`.

Then launch **HydroControl** from your application menu, or:

```bash
hydrocontrol
```

The desktop app is a window around the UI that `hydroc-server` serves. If the
service isn't running, the app offers to start it through a normal
authentication dialog. If GTK4 / WebKitGTK are not installed the installer
skips the window; **http://127.0.0.1:8781** in a browser still shows the UI,
but changing settings needs the app, which passes the daemon's token.

It binds to loopback only — nothing is exposed to your network. Opened in a
plain browser the page is **read-only**: every change needs the token in
`/run/hydroc/token`, which only root and the user at the keyboard can read, and
the HydroControl window passes it for you. Scripts send it as a header:

```bash
curl -H "X-HydroControl-Token: $(cat /run/hydroc/token)" -X POST ...
```

---

## Why it needs root, and why there's a daemon

Two things are unavoidable on this kind of hardware:

**Root.** EC access goes through `/proc/acpi/call`, and the keyboard needs raw
USB. Neither is available unprivileged. The daemon holds root; the UI in your
browser does not.

**A daemon.** The EC keeps most settings in **volatile memory** — the
performance mode, and on some machines the charging profile and the CPU power
limits too. They revert to factory defaults on every power cycle. Windows solves this with a background service; so do we.
Without it, nothing you configure survives a reboot.

This is why the UI shows a drift banner after booting: it reads *actual hardware
state* rather than trusting a saved preference, and tells you when the two
disagree. **"Re-apply" pushes your saved settings back.**

---

## Something's wrong

**The app tells you.** When a check fails — most often after a kernel or system
update — a banner appears at the top of the UI naming what broke, why, and what
fixes it. If it is the kernel module, there is a **Repair** button that rebuilds
and reloads it in place. You should not need to know that a system update means
re-running the installer.

The same diagnosis is available from the terminal:

```bash
make doctor          # or: sudo python3 -m hydroc.cli doctor
```

### A change didn't take, and you want to know why

The daemon logs every change it makes, the old value and the new, every one
it refused and why, and a traceback for anything that broke. It starts by
saying which build it is and which machine it found:

```bash
journalctl -u hydroc-server -f            # follow it
journalctl -u hydroc-server -p warning    # just what went wrong
```

The app shows the same log: **Settings → Show logs** opens a pane on the right with
the daemon's last 5000 lines and each new one as it's written, with a search box
that looks back through them. The journal keeps more, and every earlier run.

It runs as a service, started at boot. To restart it, use `sudo systemctl
restart hydroc-server`, not a second `sudo python3 -m hydroc.server`: a second
copy can't have the port, and says so.

### "hwmon is down" / most controls missing

The kernel module isn't loaded. Most often a **kernel update** — the module is
built against one kernel version and rejected by the next:

```bash
make repair
```

That rebuilds and reinstalls it — the **Repair** button in the UI runs the same
code. It only acts on what `doctor` reports broken: a module to rebuild,
`acpi_call` to load, or a driver to reload when the EC stops listening. With DKMS this should not recur, since the module rebuilds itself on
kernel updates — unless a kernel was installed offline, when DKMS couldn't fetch
the driver's source; Repair builds it then. If it keeps happening, `doctor` will
report the driver as "NOT DKMS-managed", and Repair registers it properly.

### A control is greyed out or missing

It isn't one of your machine's capabilities yet: each is unlocked only once it
has been measured on that machine. Your machine's page (see
[Machines](#machines)) says which, and `hydroc.cli status` lists what the
machine supports and why the rest is unavailable.

### Keyboard RGB unavailable

`doctor` names the actual reason — read what it says beside the check rather
than guessing, because the three causes need different fixes:

```bash
sudo python3 -m hydroc.cli doctor
```

**"ite8291r3_ctl not installed"** — install it *as the user who runs the
daemon*. Under `sudo` the library is found via `SUDO_USER`'s home, so installing
it as root only will not help:

```bash
pipx install ite8291r3-ctl
```

**"ITE keyboard (048d:600b) not found on the USB bus"** — confirm the device is
actually there. If `lsusb` lists it and this still fails, that is a bug worth
reporting:

```bash
lsusb | grep -i 048d
```

**"...has no attribute 'usb_channel'" or "an API this build does not know how to
drive"** — `ite8291r3-ctl` changed its API between releases. 0.3 and 0.4 are both
supported; anything newer may not be. `doctor` prints the version beside the
keyboard check. Report it, and pin a known-good release meanwhile:

```bash
pipx install --force ite8291r3-ctl==0.4
```

**Colours apply but revert, or writes fail intermittently** — something else is
holding the device. One owner per device: hydroc-server drives the keyboard
and the chin bar, so stop anything else that talks to `048d:600b` or
`048d:7001` (an old `kbctrld` from earlier versions, OpenRGB):

```bash
systemctl status kbctrld     # left over from an older install? disable it
```

### The UI looks stale after an update

Hard-reload the page: `Ctrl+Shift+R`.

---

## Diagnostic scripts

The scripts in `tools/` ship alongside the app ([tools/README.md](tools/README.md)).
None is needed for normal use — they exist so you can answer hardware questions
on *your* machine instead of trusting what was observed on the development one.
The chin bar ones write only to the chin bar, which is volatile: a full power
cycle clears anything they do. A chassis may have its own, described on its page.

### Chin bar effects — what this bar actually runs

The chin bar controller (ITE 8233, `048d:7001`) has no published effect
support: `tuxedo-drivers` implements static for it and returns `-ENOSYS` for
everything else. Every mode this app offers was confirmed by running each one
twice, red then blue, and recording whether it animated and whether the colour
followed:

```
  static     static,   colour follows palette
  breathing  animated, colour follows palette
  wave       animated, colour IGNORED
  clash      animated, colour follows palette
  catchup    animated, colour IGNORED
```

Flash was ruled out — it switches the bar off at every colour source and
direction byte. Breathing only animates when driven from the 8-entry colour
list, not from a single palette slot, which is why it is driven that way.

The probe that established this (`lb_mode_probe.py`, with a `--variants` pass
for modes that misbehaved) was retired once the protocol moved into
`vendors/components/ite8233.py`. It is in git history if you want to re-run it on another
machine; a bar that disagrees with the table above would be a firmware
difference worth reporting.

### `tools/lb_set_color.py` — set the chin bar from a script

A minimal one-shot setter with no dependencies on the rest of the app — useful
for confirming the bar responds at all without starting the daemon, and for
driving it from your own scripts:

```bash
sudo python3 tools/lb_set_color.py FF8800          # solid colour
sudo python3 tools/lb_set_color.py FF8800 40       # solid colour, brightness 40/100
sudo python3 tools/lb_set_color.py --breathe 5 100 8CBF73   # speed, brightness, colour
sudo python3 tools/lb_set_color.py --off
sudo python3 tools/lb_set_color.py --test          # walk through colours interactively
```

---

## GPU mode — iGPU / dGPU / Dynamic

Set this from **System → Graphics mode** in the app, in the BIOS, or from the
command line. Either way the BIOS applies the change at the next boot, so **a
reboot is always required**. Which modes your machine has, and where its
firmware keeps the setting, is on its page.

```bash
sudo python3 tools/gpu_mode.py              # show the current mode
sudo python3 tools/gpu_mode.py --set dynamic
```

> [!WARNING]
> **iGPU-only can leave you without a desktop, and the only way back is the BIOS.**
> Reported on a LUKS-encrypted machine: the root filesystem decrypted, then no
> session ever started. If your system has been configured to expect the
> discrete GPU — an `/etc/X11/xorg.conf` pinning a `BusID`, which **EnvyControl
> writes**, or environment variables naming `nvidia` or a specific
> `/dev/dri/card*` — those stop being true the moment the dGPU leaves the bus.
>
> The app now checks for this before writing and lists what it finds. From the
> command line there are two gates, for two different mistakes:
> `sudo python3 tools/gpu_mode.py --set igpu` asks you to type the mode name before
> it writes anything — pass `--yes` to skip that — and refuses outright unless
> you also pass `--accept-risks` when the pre-flight found something.
>
> **Recovery: enter the BIOS setup at power-on and set the graphics mode back
> there.** The BIOS writes the same setting and needs no working Linux.
>
> Switching from **dGPU-only** to iGPU-only is the riskiest jump on a machine
> whose iGPU leaves the PCI bus in dGPU-only — nothing can verify it works
> first. Go via **Dynamic**, reboot, confirm the desktop comes up on the iGPU,
> then switch.

**One side effect worth knowing about before you pick dGPU only.** With the
iGPU off the bus, NVIDIA is the only GPU anything can render on, and WebKitGTK's
frame sharing is unreliable there — application windows built on it, this one
included, can dissolve into horizontal streaks after a few minutes and need
reopening. HydroControl detects that case and works around it for its own
window, so you should not see it here; other GTK/WebKit apps on your desktop
may still be affected.

**This is a real hardware switch, not a software preference.** It is worth being
clear about the difference, because it is easy to conflate: `envycontrol` and
similar tools change which GPU the graphics stack *renders* on. They cannot move
the display mux or remove a GPU from the bus, on this or any laptop. Selecting
iGPU-only here genuinely powers down the discrete GPU, which is why the battery
saving should be larger than any software-only approach — though nobody has yet
put a number on it, and it would be worth measuring rather than assuming.

**This is a firmware setting, and that makes it different.** Everything else this
application touches lives in volatile EC RAM, where a full power cycle restores
factory defaults. EFI variables are not volatile: a power cycle will not undo a
GPU mode change. Changing it back — from the app or from the BIOS — will.

It is not, however, a hack. The maker's Windows app writes the same firmware
setting from userspace and then asks you to restart; that is what its
"restart required" warning is. Doing it from Linux is the same mechanism, not a
workaround for a missing one.

The app only ever writes values the firmware itself produced, refuses
to act if the firmware holds anything it does not recognise (or, where the
setting is mirrored, if the copies disagree), and backs it up before writing. It asks for confirmation because the change
outlives a power cycle, not because it is unsafe.

---

## Factory colour profile

On machines whose maker keeps one, each panel was measured at the factory and
its ICC profile is held on the maker's server, looked up by your machine's
serial number. The Windows app's colour management "Restore" fetches it; so
does this:

```bash
sudo python3 -m hydroc.cli icc fetch     # or "Get factory profile" in System
python3 -m hydroc.cli icc apply          # as yourself, not root
```

Fetching sends your serial number and panel model to that server — for a
Uniwill chassis, `iccprofile.uniwill.com.tw`, over plain HTTP, the only way it
answers, and exactly what the Windows app does. The profile is stored in
`/var/lib/hydroc/icc/`.

`icc apply` is for **Hyprland with hyprmoncfg**: it adds the profile to every
saved hyprmoncfg profile that includes the built-in panel, and to the current
rule, backing up each file as `*.hydroc-bak`. hyprmoncfg regenerates the live
file on every display change, so a layout that is not saved as a profile loses
the line at the next hotplug — `hyprmoncfg save NAME`, then apply again.

Without hyprmoncfg, add `icc = "/var/lib/hydroc/icc/<panel>-factory.icc"` to
the panel's monitor rule yourself (`icc status` prints the exact line). On
GNOME or KDE, import the file in the colour settings.

---

## Display colour modes

The Windows app's Standard / Gaming / Video / Read / Custom, each with its own
brightness, colour temperature and R/G/B. Pick one on the **System** page, or:

```bash
python3 -m hydroc.cli display read
python3 -m hydroc.cli display custom temperature=5000 blue=110
python3 -m hydroc.cli display custom reset
```

**Hyprland only.** Windows writes these into the display's gamma ramp — which
is exactly where Hyprland loads the factory calibration above, so copying it
would throw the calibration away. These use Hyprland's colour matrix instead,
applied on top. A matrix scales channels, so Windows' contrast slider and
Video's lifted blacks are not offered; 6500 K, the panel's calibrated white
point, is neutral.

Hyprland resets the matrix when the program holding it exits, so a small
service runs in your session. `make install` installs it as a user unit; start
it from your Hyprland autostart:

```lua
hl.exec_cmd("sh -c 'systemctl --user import-environment WAYLAND_DISPLAY XDG_RUNTIME_DIR && systemctl --user start hydroc-display'")
```

The desktop app also starts it when it opens. Only one program can hold the
colour matrix — if **hyprsunset** is running, the card says so; stop one.
Settings are saved per user, in `~/.local/state/hydroc/user.db`.

---

## Safety

**EC settings are volatile.** Everything this writes lives in EC RAM and clears
on a full power cycle. If you get the machine into a state you don't like,
**shut down fully and boot again** — the EC returns to factory defaults. That is
a genuinely good safety property and worth remembering.

**The one exception is graphics mode.** It lives in EFI variables, which are
non-volatile — a power cycle will not undo a change there, unlike everything
else here. The app can write it, behind a confirmation, using only values the
firmware itself produced; changing it back from the app or the BIOS is what
undoes it.

**The model guard is not decoration.** EC register layouts differ between
chassis. The same address that sets a power limit here could mean something else
entirely on another board. Don't bypass the DMI check.

**Power limits are bounded** by what the machine's description allows; the UI
warns you before a setting that leaves the machine sluggish.

**Writes are verified.** Every EC write is read back and confirmed. The firmware
accepts some writes it then ignores — the daemon catches that and reports a
failure rather than claiming success.

---

## The LPP cooling dock

If you have the **LPP** (Liquid Propulsion Package, sold by Eluktronics) external liquid
cooler, HydroControl can drive its fan and pump, and its light. It is a
Bluetooth LE device, not part of the laptop: `hydroc-server` holds its link on
a thread of its own, and the UI shows a **Cooling dock** section once it's
connected. The light is on the **Lighting** page: the system's (left as the
dock sets it), off, or static, breathing, rainbow or breathing rainbow, and
on the LCT22002 also spiral, rotating rainbow and fast colour wave.

On a machine whose family has the dock in `config/`, the server looks for it,
provided bleak is importable by root:

```bash
sudo pacman -S python-bleak                    # must be importable BY ROOT
sudo make install
```

With no dock in range it rescans once a minute. If you don't have one, or
want another program to drive it, turn the link off:

```bash
sudo systemctl edit hydroc-server     # add, under [Service]: Environment=HYDROC_LPP=off
sudo systemctl restart hydroc-server
```

Already using LibreLPP? Your settings migrate as a file copy — HydroControl
reads its `state.json` format directly, from this path until it first
keeps the dock's state of its own (then it takes the file in):

```bash
sudo install -Dm644 ~/.config/lpp/state.json /etc/hydroc/lpp.json
```

**One owner per device.** If you already run [LibreLPP](https://github.com/Sebastian-Alexis/LibreLPP),
stop it first — two processes cannot hold the same BLE connection:

```bash
systemctl --user disable --now lpp-daemon
```

**Disable it, do not just stop it.** If both are enabled they will race for the
BLE connection at every boot, and which one wins is a coin toss.

The dock forgets its settings when it loses power, the same way the EC does, so
HydroControl saves what you set and re-sends it on every reconnect. Bluetooth
writes here are unacknowledged, so the values shown are what was *sent*. What
the dock does report is its flow meter: the page shows "coolant flowing" or
"no coolant flow", and each change goes to the journal
(`journalctl -u hydroc-server | grep flow`).

**Fill & bleed air.** After filling the reservoir or reconnecting the hoses, or
when the dock reports no flow, press **Start filling** on the dock's page. The
pump pulses at full duty for about a minute, with the fan at 50 %, to push the
air out of the loop, then your curves take over again. If the dock keeps
reporting no flow, check the reservoir and the hoses: it shuts itself off
(lights flashing) when the flow stays down.

Not finding the dock? It must be powered on and in range. To target it by
address instead of by name:

```bash
bluetoothctl devices                  # find its MAC
sudo systemctl edit hydroc-server     # add, under [Service]: Environment=HYDROC_LPP_MAC=XX:XX:...
```

---

## Licence

**MIT** — see [LICENSE](LICENSE). Use it, fork it, ship it; keep the copyright
and permission notice with any substantial portion you redistribute.

One carve-out: **`patches/` is GPL-2.0-or-later**, because it is compiled into
the kernel's GPL platform drivers. The driver's own source isn't in this
repository; DKMS fetches it for each kernel. That is a one-way boundary — MIT
code may be used inside a GPL work, but nothing may be copied out of
`patches/` into `hydroc/`, `install/` or `vendors/`.

`ite8291r3-ctl` and `acpi_call` are GPL-2.0 and are installed separately by you;
they are not redistributed here.

The LPP Bluetooth protocol was established by
[LibreLPP](https://github.com/Sebastian-Alexis/LibreLPP) (MIT, Copyright (c)
2024 sra). Our implementation is written against those protocol facts rather
than copied from that code, but the knowledge is theirs — see
[DESIGN.md](docs/DESIGN.md) §3.5. The fill routine and the flow meter are
documented by [watercooler-manager](https://github.com/tomups/watercooler-manager)
and Uniwill Control Utility (both GPL-3.0); only those facts are used, no code.

Hardware details throughout — register addresses, packet layouts, bit
assignments — are facts about the machine and carry no licence. Where they came
from a published driver, that driver is credited in [DESIGN.md](docs/DESIGN.md).

---

## Feedback

Useful things to include:

```bash
sudo python3 -m hydroc.cli doctor
sudo python3 -m hydroc.cli state --json
uname -r
```

Plus what you expected versus what happened. If a control did nothing, the
server's terminal output matters — it logs the per-setting result of every
apply. For anything involving the chin bar, include the table from
the chin bar effect table under [Diagnostic scripts](#diagnostic-scripts).

Particularly interested in:

- What your machine's **charging modes** do, measured over a full cycle.
  Establishing it took months on the first machine, so long-run battery
  observations are genuinely valuable.
- Anything that differs from what `config/` says about your model, with your EC
  and BIOS versions. Firmware revisions vary, and the config records which ones
  were verified.
