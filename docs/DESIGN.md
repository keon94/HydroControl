# OpenChassis — design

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
moved to its README. The write-ups behind 3.3 and 3.5 were about one controller
and one dock, and moved beside their code in `vendors/`; those two sections
now describe what the engine sees. The numbers that stay are unchanged, so
references to them still hold.

---

## 1. Two rules that govern everything

**Resolve, never hardcode.** `hidraw*` and `hwmon*` indices are assigned at
enumeration/probe order and change across reboots and USB changes. Hardcoding either is
the single most common source of "works sometimes" bugs — it cost this project weeks on
the lightbar.

| Surface | Resolve by |
|---|---|
| Lightbar | hidraw whose `uevent` carries its USB ids (§3.3) |
| Keyboard | its USB VID/PID |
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
a machine: the same controller behaves the same in any laptop that has it, and
a peripheral outside the laptop (§3.5).

---

### 3.3 Lightbar

A lightbar is a one-colour light with a few effects: a `LightbarAdapter`
(`vendors/protocols.py`), built by the loader from the machine's
`peripherals.lightbar` in `config/`, which names its controller and its USB
ids. The engine asks it whether it is there, which effects it runs, and to run
one at a speed (1 fastest to 10), a brightness and, where the effect takes one,
a colour. It reports nothing back, so what it shows can't be read: the user's
choice is kept in the profile and sent again by the apply (§5). The page shows
speed slower→faster and inverts it at the boundary (`wireSpeed`,
`web/src/lighting/lighting.ts`).

One controller is implemented: the [ITE 8233](../vendors/components/ite8233.md),
over hidraw. Its packets, its effects and what was learned about them are there.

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

### 3.5 External cooling dock

A cooling dock is a peripheral outside the laptop: no EC register reaches it
and no sysfs node describes it. The engine knows one kind, a Bluetooth LE
peripheral that takes frames on one characteristic and notifies on another.
What it advertises as, its characteristics, its fan range, its pump modes and
its light's effects are the family's `dock:` in `config/`; the frames are the
family's `DockAdapter` (`vendors/protocols.py`), which the engine reaches as
`machine.peripherals().dock`. The engine never builds a frame. One dock's
protocol, and what was learned about it, is in
[`vendors/brands/eluktronics/lpp.md`](../vendors/brands/eluktronics/lpp.md).

**A service in the server, on its own thread.** `engine.dock.service`'s
`DockService` is one of `openchassis-server`'s services (§6). It runs the BLE
link on a thread with its own asyncio loop, and `/api/dock/*` runs each request
on that loop (`DockService.call`). `bleak` is async and the HTTP server is
synchronous, so the link has its own loop, and a scan or reconnect backoff
waits there, not in a request or under the EC lock. The dock is optional
hardware, so `bleak` is imported only when config/ gives the machine a dock.
One owner per device — the same rule the lightbar follows — is the server's: a
second copy can't bind its port and stops before starting anything. With no
dock in config/, no `bleak`, or `OPENCHASSIS_DOCK=off` in the server's
environment there's no link, the UI hides the section, and nothing else
degrades. `bleak` must be importable **by root**: the server runs under
systemd, so a `--user` install is invisible to it (§4.4).

**Connected or not is an event, and it decides the cooling.**
`engine/dock/events.py` watches the kernel's Bluetooth links
(`/sys/class/bluetooth/hci0:<handle>`, a uevent when one is made or lost). It
then asks BlueZ which devices are connected, and the dock adapter whether one
of them is the dock: by the address the dock service saved, or by name. While
it is connected the machine is on the dock's cooling, which the family's
`dock:` names (for example `cooling: water`); otherwise it is on air. This is
independent of the dock service: it follows the link, not `bleak`.

**Connecting.** An address the owner pinned (`POST /api/dock/address`,
Cooling dock -> Advanced on the page; kept with the dock's state) is the only
one tried. Otherwise the order is: the remembered address
-> whatever BlueZ already knows -> a scan -> **a directed BlueZ connect
(`bluetoothctl connect <addr>`), then attach again**. The last step is for a
dock that stops advertising once it has been connected and dropped: a scan
never finds it again, and bleak can't connect to a device missing from BlueZ's
discovered-object tree. A cached address is not a reachable device, so "BlueZ
knows it" is never read as "we can connect to it". Once connected, the
adapter's init frames go twice (`init_frames`) and its trailer once, after the
first pass (`init_trailer`); then what the user chose follows.

**Writes are unacknowledged.** Nothing confirms that the dock acted on a frame,
so `status()` reports `verified: false` and the UI says so, rather than
implying a readback the transport cannot provide. What the dock sends on its
notify characteristic is kept, the last 40 notifications with timestamps
(`status()["notifications"]`). Its flow meter, where the adapter reads one
(`DockAdapter.flow_of`), comes from those: each change goes to the journal, and
the UI shows it beside the connection.

**Fan and pump: the system's, or a curve the server follows.** Each is
independently `null` (the system's) or a curve,
`{"points": [[°C, value], ...], "hysteresis_c": n}`: 30-100 °C in whole
degrees, 1-16 points, the value a fan % or a pump mode, never falling as the
temperature rises (`engine/dock/curves.py`, pure). The system's sends nothing
after the connect sequence. A dock that never reports its state makes "the
system's" mean "what the connect sequence set, or what other software sent
since". Handing a device back sends the connect default once, so it doesn't
keep the curve's last value. A curve is followed against the hotter of the CPU
and GPU, the same reading the telemetry uses (`hardware.reader("sensors")`),
every `FOLLOW_SECONDS` (2 s). Temperature has no event to wait for, so this is
the one timer the dock service keeps. A frame goes out only when what the curve
says changes. The fan interpolates between points. The pump holds each point's
mode up to the next point: its modes are steps, and nothing is known about
values between them. Hysteresis is the curve's own: the temperature it reads by
rises at once but falls only once the real one is `hysteresis_c` below it, so a
value set on the way up is held until the temperature has fallen that far. The
curve lives here; the dock only ever sees the fan and pump frames it already
takes.

**A pump mode may stop the pump.** In config/ it is the mode with
`stops: true` (`DockAdapter.pump_off`), and it is the lowest step. A curve may
use it only at its cool end, must not end on it, and must start the pump again
by 75 °C (`PUMP_OFF_MAX_C`). The page checks this as the curve is dragged and
won't send a curve that breaks it; the server refuses one anyway. A stopped
pump nobody is watching is started again (the dock's default) when the
temperature can't be read or the service stops: SIGTERM cancels the server so
the stop path runs. A crash still leaves it as it was until the restart (10 s
later) reconnects.

**The fill routine.** Where the adapter has one (`DockAdapter.prime_steps`), it
pushes air out of the loop. The dock service runs it as a task; the curves send
nothing while it does and take over again however it ends, once the dock has
left fill mode and gone back to what the connect sequence sets.

**The light: the system's, off, or an effect.** The effects a unit runs are the
adapter's (`light_effects_of`), by the unit's advertised name, which the dock
link reads from BlueZ on connect and keeps in the dock's state
(`engine/dock/state.py`). The user's choice (`engine/dock/light.py`) is kept in
the dock's state as `{"effect", "color"}`: `system` sends nothing beyond the
connect sequence; anything else is sent when set and again after every
connect, so it can be chosen while the dock is away. Handing it back sends the
default once, as the curves do. The Lighting page sets it
(`POST /api/dock/light`).

The dock link keeps only its own state (curves, light, the dock's address).
Another program holding the link has to be stopped.

---

### 3.9 Power Saver ✅ verified on hardware — Linux-only, not from the maker's app

Measured on one machine, under CachyOS; the levers are generic Linux ones.

`power_saver: auto | on | off` (default `auto`): on unplug, a bundle of levers chosen
by measurement; on plug-in, everything given back. `engine/battery/powersaver.py`, driven by
openchassis-server's power watcher, a subscriber to `engine/battery/events.py` (§6, rule 5).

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
(`/proc/driver/nvidia/gpus/<bdf>/power` says "Disabled by default", as driver 620
has said on one machine, so nothing else matters), a display is lit on one of its own outputs (an HDMI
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

State lives in `/run/openchassis/power-saver.json`, cleared on reboot along with every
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
(now `engine/lighting/keyboard.py`) found it by searching `$HOME` and `~$SUDO_USER` — which works under `sudo`, and
fails under systemd, where `HOME=/root` and `SUDO_USER` is unset.

Nothing about the machine changed. The *launch path* changed: the desktop app
starts the daemon with `pkexec systemctl start openchassis-server` instead of
`sudo python3 -m engine.server`. Same machine, same library, same user — and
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
| Lightbar colour/effect | controller RAM | No — saved in the profile and re-sent by the apply |
| Dock fan / pump / light | dock RAM | No — the server's dock service re-sends intent on every reconnect |
| EC settings | EC RAM | Mostly no — each chassis's README says which, as measured |

The maker's Windows software solves this with a background service whose job is
re-applying EC settings at boot. That is not installer scaffolding; it is
load-bearing, and OpenChassis has the equivalent: the server's `apply` service, once
at boot and after every resume (`engine/apply.py`).

---

## 6. Application architecture

As built:

| Piece | Runs as | What it does |
|---|---|---|
| `openchassis-server` (`engine/server/`) | root, systemd, enabled at boot | The one process that touches the hardware: EC, hidraw, libusb, driver sysfs and the dock's BLE link. Serves the page (the Svelte build, `web/dist/`, at `/`) and a loopback API on `127.0.0.1:8781` (FastAPI on uvicorn). Its jobs are services inside it, below. |
| desktop app (`desktop/window/`) | user | A GTK4 + WebKitGTK window on the same UI. Starts or repairs the daemon through pkexec, without blocking the window. |
| tray icon (`desktop/tray/`) | user, XDG autostart | A StatusNotifierItem with a `com.canonical.dbusmenu` menu, over Gio alone (no toolkit): the figures in its tooltip and, live, in its menu (changed in place by ItemsPropertiesUpdated; `enabled` always sent, as Plasma applies only the properties sent), the presets in its menu, through the daemon's API. One per session (`io.github.keon94.OpenChassis.Tray` on the session bus). |
| `engine.cli` (`engine/cli/`, on Typer) | either | status · state · telemetry · drift · apply · doctor · locks · icc · profile; a module per concept, the root app built from a table of commands (`engine/cli/app.py`). The service never imports it. |

**One process, separate services.** What the server does on its own is a `Service`
(`engine/core/services.py`), started in order, stopped in reverse, and reported at
`GET /api/services`. One that fails to start is logged and reported; the others run.

| Service | Where | What it does |
|---|---|---|
| `apply` | `engine/apply.py` | The saved settings into the hardware: once a boot (a mark in `/run/openchassis` stops a restart doing it again) and after every resume (§5). On the events hub's worker, ahead of what acts on the hardware. |
| `tokens` | `engine/security/apitoken.py` | The app's API token. |
| `profile-button` | `engine/performance/button.py` | The keyboard's profile key. |
| `lock-keys` | `engine/keyboard/lockkeys.py` | Num and Caps Lock as a desktop session starts. |
| `presets` | `engine/performance/service.py` | Presets that follow the cooling and the power source. |
| `power` | `engine/battery/watcher.py` | Power Saver and lighting on battery. |
| `dock` | `engine/dock/service.py` | The cooling dock's BLE link, on its own thread and loop (§3.5). |
| `events` | `engine/core/events.py` | Kernel uevents and logind's wake-ups, for the services above. Last, so their subscriptions are in place when it first reads. |

**The HTTP surface.** `engine/server/` is a FastAPI app over one `Daemon`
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

**Its log, in the app.** Beside the journal's handler, `engine/support/logs.py`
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
`kind` (`engine/server/models/events.py`), so both generated clients type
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

`engine/server/broadcast.py` keeps the open streams and the one task that
samples for them, at the interval picked in Settings, only while one is
open. The machine is read once for all of them. Each listener has a queue
of 32 and loses its oldest events if it falls behind. A stop ends the
streams first (`DaemonServer`), so the server doesn't wait out its grace
period for them. The readings and figures are composed once
(`engine/server/feed.py`), for their GETs and the stream alike.

The page reads the stream with the generated client and fans it out
(`web/src/lib/stream.svelte.ts`, `dispatch.ts`). The tray and the window
read it with libsoup 3 on their GLib loop (`desktop/stream/`). The DMS
widget reads it through `curl` in a Quickshell `Process`.

**Where it's kept.** `engine/storage/` is how the app keeps things, apart
from what it keeps. A `Store` hands out `Section`s by name; a section is a
set of keys with JSON values, read whole and changed by `update(change)`:
the change gets what is kept and returns what to keep, with nothing else
writing in between (`base.py`). Behind them: SQLite (`sqlite.py`), a JSON
file (`jsonfile.py`: a command's `--profile`) and memory (tests). Each concept has its own class or functions
over a section and doesn't know which it has: the profile
(`core/profile_store.py`), the dock's state (`dock/state.py`), the firmware
the owner accepted (`core/gate.py`), the boot capture (`core/found.py`),
the tray's figures (`desktop/tray/prefs.py`), the display's modes
(`display/daemon.py`).

| Store | File | Written by | Sections |
|---|---|---|---|
| the machine's | `/var/lib/openchassis/openchassis.db`, 0644 | the service, as root | profile, dock, accepted_firmware, found_at_boot |
| each user's | `$XDG_STATE_HOME/openchassis/user.db` (`~/.local/state`) | that user | tray, display |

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
read; `openchassis profile import` takes a profile in.

What stays a file: `/run/openchassis` (the EC lock, the token, the mark that
the settings were applied this boot, Power Saver's and the battery
lighting's state, all for this boot only), the panel's colour profiles in
`/var/lib/openchassis/icc/`, the desktop's palette in `~/.config/openchassis`, and
the page's layout in the browser's localStorage.

They were separate units until 2026-12-16 (`hydroc-apply`, `hydroc-resume`, `hydroc-lpp`).
The split bought nothing the packages don't already give, and cost a second owner of
the hardware at boot and on resume: the oneshots wrote the EC while the server might
be writing it too. In one process, apply and the subscribers take turns on the hub's
worker and share one EC lock.

**Where things live.** `engine/` is the engine, one subpackage per thing a
user can control: `performance` (the machine's modes, presets, the profile
button), `fans` (fan curves and their profiles per cooling), `gpu`, `battery`,
`lighting`, `keyboard`, `display`, `lpp`; plus `core` (which machine, the
settings surface; the saved profile in `core/profile_store.py`), `security` and `support` (the doctor's
checks in `support/health.py`). `engine/cli/` and `engine/server/` stay at the top: they
serve every feature. The interfaces sit beside it, one language each:
`web/` (the page the daemon serves, and its TypeScript client in
`web/client/`) and `desktop/` (the window, `python -m desktop`; the tray
icon, `python -m desktop.tray`; the shell plugins in `desktop/plugins/`;
its Python client in `desktop/client/`; `desktop/consts_shell.py` holds
what the window and the tray share). `api/` is what both clients are made
from: the OpenAPI document and its generator (`make clients`). `install/` installs all of it, the units
in `install/systemd/` included. `hardware.py` still holds every feature's
settings; it splits into the subpackages once the retired machines' code is gone.

**Which machine it is.** `engine/core/machine.py` asks `vendors/` once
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
   - A preset (`engine/performance/presets.py`) is a mode plus CPU power,
     GPU power and the CPU's frequency range (`presets.SETTINGS`), each its
     own or the system's. The built-in presets are the
     machine's modes: they leave the rest to the system, but a mode in
     `config/` may give its built-in CPU limits of its own (core.yaml's
     mode `cpu_power`, checked against the variant's `cpu_power` by the
     loader), and then those are written with the mode: what each mode's
     firmware does on its own, as measured. One machine's are in
     [`vendors/brands/eluktronics/README.md`](../vendors/brands/eluktronics/README.md).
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
     (`engine/dock/events.py`), the running preset's settings for the new
     cooling are put in force. If what's running matches no preset,
     nothing is applied. At start nothing is applied either, unless
     what's running is a preset's settings for another cooling.
   - A preset may be named for each power source, under
     `preset_on_power`: `ac` (the brick), `usbc` (a USB-C supply that
     powers the machine) and `battery`. A USB-C supply counts only while
     the battery isn't discharging; one that offers power the machine
     isn't taking (a dock giving too little) is battery
     (`engine/battery/supplies.py`). On a change of power source
     (`engine/battery/events.py`), the one named is put in force, in the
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
     interval (`engine/support/monitoring.py`): the EC (temperatures, fans,
     battery) and the kernel (CPU load, clock and package power, and the
     GPU's figures when asked). Each is a `Sampled` that reads again only
     once its last reading is 0.9 of an interval old, so many windows asking
     cost the hardware no more than one. The intervals are the profile's
     (`monitor_ec_ms`, `monitor_kernel_ms`), set by `POST /api/monitoring`
     within the bounds of `config/app.yaml`; a saved one outside them, after
     the bounds move, is the default. The event stream (`/api/events`)
     sends the readings at the faster interval, so the pace is the daemon's.
   - The figures shown, in the window's Statistics pane and the tray's
     tooltip, are defined once (`engine/support/stats.py`): each reads keys
     of the telemetry, and of the dock's status, and is served as text by
     `GET /api/stats?items=…` and on the event stream (`?stats=…`), with the
     count of presets put in force. The GPU is asked only for the GPU's figures,
     the dock only for its own. `GET /api/stats/catalog` lists them.
   - The battery's charge and rate between the EC's reports
     (`engine/battery/estimate.py`): the EC can report the charge in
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
     order (`engine/performance/tools.py`): other programs, for what the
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
     (`engine/server/guard.py`), as it's a root program's output. The
     change's error, which an apply's status shows openly, is just the exit
     status.
   - What cools is part of a preset. Each cooling's settings name a fan
     profile of that cooling (`fan_profile`) and, in a dock's cooling, a
     dock profile (`dock_profile`); either left out is the system's, and a
     built-in leaves both to the system. Putting the preset in force writes
     the fan profile's curves in the same apply as its mode and power, then
     sends the dock profile to the dock's link (`engine/dock/profile_service.py`).
     So when the cooling changes, the fans and the dock follow with the
     preset; nothing else moves them. Which fan and dock profile is in
     force (`fan_profile`, `dock_profile` at the top of the profile) counts
     in telling which preset is running. Fan boost is carried across.
   - Fan profiles (`engine/fans/profiles.py`, under
     `fan_profiles_by_cooling: {air: {name: curves}, water: {...}}`) are a
     cooling's own: one for water is made, changed and named apart from
     air's, and the same name may be used in each. The machine's own
     curves are offered in every cooling. Dock profiles
     (`engine/dock/profiles.py`, under `dock_profiles`) are a fan curve and a
     pump curve each, either the system's; `System` is the dock's own. The
     profiles' packages know nothing of presets: `engine/performance/cooling.py`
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
4. **One owner per device.** Two processes writing the lightbar produced the
   original intermittency. The daemon owns the hardware, and clients talk only to
   the daemon.
5. **Told, not polling.** What the daemon reacts to arrives as an event.
   - Each package with something to react to has an `events.py` holding a
     `Watch` (`engine/core/events.py`). A Watch is one piece of state, how to
     read it, and which kernel subsystems' uevents can mean it changed. For
     example, `engine/battery/events.py` watches mains, USB-C or battery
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
not), and carries a token from `/run/openchassis/token` (mode 0400), owned
by the active seat0 user as logind reports it, and reissued when that user
changes (`engine/security/apitoken.py`). A client that cannot read the token gets a
read-only app. `acpi_call` is root-only by nature, which is another reason EC
access stays in the daemon.

A preset's CPU and GPU tools (`engine/performance/tools.py`) are other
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

Before any of that writes, the firmware gate (`engine/core/gate.py`) must be
open: the machine supported, and its firmware measured or accepted by the
owner. Until then the services don't start and POSTs get 423. The states and
the owner's three answers are in docs/declarative-vendors.md, "The startup
gate".

What root runs is root's too. The installer deploys the checkout to
`/opt/openchassis` (`install/deploy.py`): git's tracked files, copied as root
0644/0755, no symlinks, staged beside the old copy and swapped in by a rename,
with a `build.json` stamp since `/opt` has no git to ask. Every unit, the
launcher and the shell plugins point there. The checkout is read through one
handle opened from `/` without following a symlink, each file with
`O_NOFOLLOW`, and a file its owner doesn't own is refused, so the checkout's
owner can't steer root into copying something else into a world-readable tree;
git runs as that owner, since a repository's config can name commands. The
window's Repair goes through pkexec only to a tree that is root's alone
(`privileged_root()`), which the deployed copy is.

---

## 7. Open questions

A component's or a peripheral's open questions live with its write-up in
`vendors/` (for example [the ITE 8233](../vendors/components/ite8233.md) and
[the LPP dock](../vendors/brands/eluktronics/lpp.md)). A machine's own open
questions live with it: its brand README, or its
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
- The dock items are in [the LPP dock's write-up](../vendors/brands/eluktronics/lpp.md).
- envycontrol integration was dropped, because it changes which GPU renders, not
  how the hardware is routed.
- The Rust/Tauri port is not part of the current plan.

---

## Credits

Much of this came from reading published work before probing. Each source is
credited in full where its facts are used, beside the code that uses them:

- **tuxedo-drivers** (TUXEDO Computers): the TDP latch and the
  charging-profile mapping
  ([Uniwill chassis](../vendors/chassis/uniwill/README.md)), and the light bar
  protocol, `ite_8291_lb.c` ([ITE 8233](../vendors/components/ite8233.md)).
  The kernel platform driver built with `patches/` for the Uniwill chassis
  derives from it.
- **OpenRGB** MR 3166: the ITE 8233 packets
  ([ITE 8233](../vendors/components/ite8233.md)).
- **[LibreLPP](https://github.com/Sebastian-Alexis/LibreLPP)** (MIT, Copyright
  (c) 2024 sra): the LPP dock's frames, UUIDs and pump encoding
  ([LPP dock](../vendors/brands/eluktronics/lpp.md)).
- **[watercooler-manager](https://github.com/tomups/watercooler-manager)** and
  Uniwill Control Utility (both GPL-3.0, facts only, none of their code): the
  LPP dock's fill routine, flow meter, pump bytes and light
  ([LPP dock](../vendors/brands/eluktronics/lpp.md)).
- **MechControl-RE**: the NVIDIA mux table in SSDT13
  ([G1 findings](../tools/diagnostics/hydroc16_g1/FINDINGS.md) §7.7).

A Windows install was never needed. The Windows app's files have repeatedly been
useful. Read them with `strings -el`, because .NET stores UTF-16 and an ASCII
scan finds nothing.
