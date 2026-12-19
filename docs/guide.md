# Running OpenChassis

Installing it, living with it, and what to do when something's wrong. How
it's built is in [DESIGN.md](DESIGN.md); what a machine is, in
[declarative-vendors.md](declarative-vendors.md); each machine's own facts
on its page under `vendors/`.

## Requirements

- A machine in `config/`. The installer checks DMI and stops otherwise.
- A kernel new enough for the machine's driver (its page says which), with
  matching headers, `gcc`, `make`, `dkms`, `patch`, and the network when a
  kernel is installed: DKMS fetches the driver's source for it.
- `python3` ≥ 3.10.
- `acpi_call`, where the machine's EC is reached through ACPI.
- `pipx` + `ite8291r3-ctl`, for a keyboard on an ITE 8291 controller.
  Install it **globally**, `sudo pipx install --global ite8291r3-ctl`: the
  daemon runs as root and won't load a copy from your home. 0.3 and 0.4
  both work; `doctor` prints which one you have.
- `bleak`, only for a machine with a Bluetooth cooling dock. Without it
  everything else works and the dock's section doesn't appear.

`make check` names what's missing in your distribution's terms. It knows
Arch and its derivatives (CachyOS, EndeavourOS, Manjaro), Fedora, and
openSUSE (untested); anything else gets generic names. On CachyOS / Arch:

```bash
paru -S base-devel dkms acpi_call-dkms python python-pipx linux-cachyos-headers
sudo pipx install --global ite8291r3-ctl
```

On Fedora, which doesn't package `acpi_call`:

```bash
sudo dnf install dkms gcc make kernel-devel-$(uname -r) python3 pipx
git clone https://github.com/nix-community/acpi_call.git
make -C acpi_call dkms.conf && sudo make -C acpi_call dkms-add dkms-build dkms-install
sudo pipx install --global ite8291r3-ctl
```

The installer needs systemd and a writable `/usr`: image-based systems
(Silverblue, Bazzite, NixOS) are refused before anything changes. With
Secure Boot on, enrol DKMS's signing key once (`make check` prints the
command).

## Install

```bash
make check      # verify prerequisites, change nothing
make install    # deploy to /opt and install (asks for sudo); again after a pull
make doctor     # later: check the install and the hardware (asks for sudo)
make repair     # fix what doctor finds broken
make clients    # after changing a route: regenerate web/client and desktop/client
```

The logic is the `install/` package: `install.py` does what's the same
everywhere, and one module per distribution (`arch.py`, `fedora.py`,
`opensuse.py`, implementing `platform.py`) answers what isn't.

**Root never runs your checkout.** `make install` copies the files git
tracks to `/opt/openchassis`, owned by root and writable by nobody else,
and installs that copy. Anything that can write to your home could
otherwise change what root runs at the next restart. An update is
`git pull && make install`; an edit in the checkout does nothing until then.
A bundle (`make-bundle.sh`) deploys the same way.

**The kernel driver.** When the stock driver doesn't know the machine yet,
the installer sets up a DKMS package that, whenever a kernel is installed,
fetches the stock driver's source for that kernel and builds it with the
machine's entry from `patches/`. Nothing is built once the stock driver
knows the machine. Running `make install` again rebuilds the driver only
when its package changed, and only for kernels that lack it;
`make install REBUILD=1` rebuilds it anyway.

**The service.** One systemd unit, `openchassis-server`, enabled at boot:
it re-applies the saved settings after every power cycle and resume and
serves the app. Where the desktop shell has them, the installer also adds
the [DankMaterialShell bar plugin](../desktop/plugins/dms/README.md) and
the matugen palette, for the user who ran `sudo`.

**The app.** Launch **OpenChassis** from the application menu, or run
`openchassis`. It's a GTK4 + WebKitGTK window on the page the service
serves; if the service isn't running, it offers to start it through the
usual authentication dialog. Without GTK4 / WebKitGTK the installer skips
the window, and **http://127.0.0.1:8781** in a browser still shows the page.

**Who may change things.** The server binds to loopback only. Opened in a
plain browser the page is read-only: every change needs the token in
`/run/openchassis/token`, which only root and the user at the keyboard can
read, and the window passes it for you. Scripts send it as a header:

```bash
curl -H "X-OpenChassis-Token: $(cat /run/openchassis/token)" -X POST ...
```

## Why root, and why a daemon

**Root.** The EC is reached through `/proc/acpi/call` or a kernel driver's
sysfs files, and the keyboard through raw USB. None of it is available
unprivileged. The daemon holds root; the page in your browser doesn't.

**A daemon.** An EC keeps most settings in volatile memory: the
performance mode, and on some machines the charging profile and the CPU
power limits too. They go back to factory defaults at every power cycle.
The maker's Windows app is a background service for the same reason.

So the page reads what the hardware actually holds rather than trusting
a saved preference, and shows a drift banner when the two disagree.
**Re-apply** puts the saved settings back.

## Something's wrong

**The app tells you.** When a check fails (most often after a kernel or
system update) a banner names what broke, why, and what fixes it. If it's
the kernel module, **Repair** rebuilds and reloads it in place. From a
terminal:

```bash
make doctor          # or: sudo python3 -m engine.cli doctor
make repair          # what the Repair button runs
```

Repair acts only on what `doctor` reports broken: a module to rebuild,
`acpi_call` to load, or a driver to reload when the EC stops listening.
With DKMS a kernel update shouldn't break the driver, unless the kernel was
installed offline, when DKMS couldn't fetch the source; Repair builds it
then. If `doctor` says the driver is "NOT DKMS-managed", Repair registers it.

**A change didn't take.** The daemon logs every change it makes (old and
new value), every one it refused and why, and a traceback for anything
that broke. It starts by naming its build and the machine it found:

```bash
journalctl -u openchassis-server -f            # follow it
journalctl -u openchassis-server -p warning    # just what went wrong
```

**Settings → Show logs** opens the same log in the app: the last 5000
lines and each new one, with a search box. To restart the daemon, use
`sudo systemctl restart openchassis-server`; a second copy can't have the
port, and says so.

**A control is greyed out or missing.** It isn't one of your machine's
capabilities yet: each is unlocked only once it's been measured on that
machine. Its page says which, and `python3 -m engine.cli status` lists what
the machine supports and why the rest isn't there.

**Keyboard RGB unavailable.** Read what `doctor` says beside the check; the
causes need different fixes:

- *"ite8291r3_ctl not installed"*: install it globally, for root,
  `sudo pipx install --global ite8291r3-ctl`. A copy in your home isn't used.
- *"... not found on the USB bus"*: check the device is there
  (`lsusb`; the machine's USB ids are its `peripherals` in `config/`). If
  it's listed and this still fails, report it.
- *"... has no attribute 'usb_channel'"* or *"an API this build does not
  know how to drive"*: `ite8291r3-ctl` changed its API. Report it, and pin a
  known release meanwhile:
  `sudo pipx install --global --force ite8291r3-ctl==0.4`.
- *Colours revert, or writes fail now and then*: something else holds the
  device. `openchassis-server` drives the keyboard and the lightbar; stop
  anything else that talks to them (OpenRGB, an old `kbctrld`).

**The page looks stale after an update.** Hard-reload it: `Ctrl+Shift+R`.

## GPU mode

Set it from **System → Graphics mode**, in the BIOS, or with
`sudo python3 tools/gpu_mode.py` (`--set <mode>`). The firmware applies it
at the next boot, so **a reboot is always required**. Which modes a machine
has, and where its firmware keeps the setting, is on its page.

> [!WARNING]
> **iGPU-only can leave you without a desktop, and the way back is the
> BIOS.** If the system expects the discrete GPU (an `/etc/X11/xorg.conf`
> pinning a `BusID`, which EnvyControl writes, or environment variables
> naming `nvidia` or a `/dev/dri/card*`), that stops being true the moment
> the dGPU leaves the bus. The app checks for this before writing and lists
> what it finds; `tools/gpu_mode.py --set igpu` asks you to type the mode,
> and refuses without `--accept-risks` when its check found something.
> Going from dGPU-only to iGPU-only is the riskiest jump on a machine whose
> iGPU leaves the bus in dGPU-only: go through the hybrid mode first, reboot,
> check the desktop comes up on the iGPU, then switch.
>
> **Recovery: set the graphics mode back in the BIOS setup at power-on.**

It's a real hardware switch: unlike `envycontrol` and similar tools, which
change which GPU renders, it moves the display mux or takes a GPU off the
bus. It's also the one setting that survives a power cycle, since it lives
in EFI variables, not EC memory. The maker's Windows app writes the same
variables and asks for a restart; the app writes only values the firmware
itself produced, refuses if the firmware holds anything it doesn't
recognise, and backs it up first.

With the iGPU off the bus, WebKitGTK's frame sharing on NVIDIA is
unreliable: windows built on it can dissolve into streaks after a few
minutes. The OpenChassis window works around it; other WebKit apps may not.

## Factory colour profile

Where the maker keeps one, each panel was measured at the factory and its
ICC profile is on the maker's server, looked up by the machine's serial
number. The chassis file names the server (`panel_profile`); fetching sends
it your serial number and panel model, as the Windows app does.

```bash
sudo python3 -m engine.cli icc fetch     # or "Get factory profile" in System
python3 -m engine.cli icc apply          # as yourself, not root
```

The profile is kept in `/var/lib/openchassis/icc/`. `icc apply` is for
Hyprland with hyprmoncfg: it adds the profile to every saved hyprmoncfg
profile that includes the built-in panel, and to the current rule, backing
each file up as `*.openchassis-bak`. A layout not saved as a profile loses
the line at the next hotplug (`hyprmoncfg save NAME`, then apply again).
Elsewhere, `icc status` prints the line to add to the panel's monitor rule;
on GNOME or KDE, import the file in the colour settings.

## Diagnostic scripts

`tools/` holds standalone scripts for answering hardware questions on
*your* machine ([tools/README.md](../tools/README.md)); none is needed for
normal use. `tools/lb_set_color.py` sets a lightbar with nothing else
running, to check it responds at all:

```bash
sudo python3 tools/lb_set_color.py FF8800 40       # colour, brightness 40/100
sudo python3 tools/lb_set_color.py --breathe 5 100 8CBF73
sudo python3 tools/lb_set_color.py --off
```

## Safety

- **EC settings are volatile.** If the machine gets into a state you don't
  like, shut down fully and boot again: the EC returns to factory defaults.
- **The GPU mode isn't.** It's in EFI variables; change it back from the
  app or the BIOS.
- **The model guard isn't decoration.** Two machines can mean different
  things at the same EC address. Don't bypass the DMI check, and don't mark
  a register writable that hasn't been measured
  ([config/brands/README.md](../config/brands/README.md)).
- **Limits are bounded** by the machine's description, and the page warns
  before a setting that leaves the machine sluggish.
- **Writes are verified.** Every EC write is read back. A firmware that
  accepts a write and ignores it is reported as a failure, not a success.

## Reporting a problem

```bash
sudo python3 -m engine.cli doctor
sudo python3 -m engine.cli state --json
uname -r
journalctl -u openchassis-server -b
```

Plus what you expected and what happened. Most wanted: what your
machine's charging modes do over a full cycle, and anything that differs
from what `config/` says about your model, with your EC and BIOS versions.
