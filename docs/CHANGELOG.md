# Changelog

## Unreleased

### OpenChassis

- **The project is OpenChassis.** The engine's package is `engine/` (was
  `hydroc/`), and everything the install puts on the system is named
  `openchassis`: the service `openchassis-server`, the launchers
  `openchassis` and `openchassis-tray`, `/opt/openchassis`,
  `/var/lib/openchassis/openchassis.db`, `/etc/openchassis`,
  `~/.local/state/openchassis` and `~/.config/openchassis`, the
  `OPENCHASSIS_*` environment and the `X-OpenChassis-Token` header. The
  desktop app's id is `io.github.keon94.OpenChassis`.
- **`sudo make install` moves an install under the former name.** It stops
  and removes `hydroc-server`, moves the service's data and the store
  (`hydroc.db` becomes `openchassis.db`) and the user's settings to the new
  places, and removes the old launchers, menu entry, icon, autostart entry,
  deployed copy, DankMaterialShell link and matugen table. A place already
  taken is never overwritten: the old path stays, with a warning.
- The page's own preferences (which statistics are shown, the panes'
  layout) are kept in the browser under the new name, so they start from
  their defaults once.
- **The chin bar is the lightbar, and `engine/lpp` is `engine/dock`.** The
  lighting route is `/api/rgb/lightbar` (was `/api/rgb/chinbar`), the
  profile's keys `lightbar_mode`, `lightbar_color`, `lightbar_brightness`
  and `lightbar_speed` (were `chin_*`), the dock's routes `/api/dock/*`
  (were `/api/lpp/*`), its log `openchassis.dock` and its off switch
  `OPENCHASSIS_DOCK`. `sudo make install` renames the saved `chin_*` keys,
  so the lightbar comes back as it was left; a drop-in that sets
  `OPENCHASSIS_LPP` needs the new name.
- **The docs name no machine outside `vendors/`.** The lightbar's and the
  cooling dock's write-ups moved next to their code
  (`vendors/components/ite8233.md`, `vendors/brands/eluktronics/lpp.md`);
  the engine's docs describe the concepts.
- This changelog starts where OpenChassis does; see the README for where
  it came from.

### The backend diagrams show what config each part is told

- `docs/architecture-backend.md` has a diagram of the config each part of
  `vendors/` reads, by level: generic (`app.yaml`, the core schema),
  chassis (its file, the fields its schema adds, its driver patches), and
  brand and model (the family's dock, each variant's measured data).

### No tester bundle

- **`make-bundle.sh` and `bundle_smoke.py` are gone.** They packed a tarball
  for testers without git, leaving out what the repository no longer holds.
  A tester clones the repository and runs `make install`, which deploys only
  what git tracks and stamps the commit (`build.json`), as before. A copy
  without git (a downloaded ZIP) still installs: every regular file in it
  is copied. A stamp without a `source` now reports `stamp`, not `bundle`.
- CI's shellcheck job went with it: no shell script ships.

### The README is about how a machine is described

- **The README is short, and leads with `config/` and `vendors/`**: what
  each holds, a register and a mode as YAML, the class that writes them,
  and how a machine is identified. It names no vendor outside the machines
  table and the fork's history.
- **`docs/guide.md`** takes what the README carried about running it:
  requirements per distribution, install, the API token, troubleshooting,
  GPU mode, colour profiles, safety and reporting a problem. Its keyboard
  advice now says what `doctor` does: `ite8291r3-ctl` is installed
  globally, for root.
- **`docs/architecture-backend.md` and `docs/architecture-ui.md`**: Mermaid
  diagrams of the layers, identifying the machine, a change end to end, the
  services, and the page's parts, event stream and editing.
- The cooling dock's use (one owner, flow, fill & bleed, an address that
  stops advertising) is on its brand's page,
  `vendors/brands/eluktronics/README.md`.

### The dock's address is pinned from the page

- **Cooling dock → Advanced** holds the dock's Bluetooth address. The field
  checks it as it's typed (six pairs of hex digits joined by colons): it
  says how far along an address is, and names the first character or pair
  that can't be one; Pin is offered only for a whole address. Pinned, the
  link connects to that address and no other, and moves to it from another
  dock at once; Unpin goes back to finding the dock by its name.
- `POST /api/dock/address` sets it (`{"address": null}` clears it), checked
  by the daemon too; `/api/dock` reports it as `pinned`. It is kept with
  the dock's state, across restarts.
- **The address no longer comes from the environment.** A drop-in that
  sets `HYDROC_LPP_MAC` (or, briefly, `OPENCHASSIS_DOCK_MAC`) does nothing:
  pin the address on the page instead.
- The message when no dock is found points to Advanced, not the environment.

### The page is Svelte: `/` serves it, and the old one is gone

- Every section is on the Svelte page (`web/src`), and the daemon serves
  its build, `web/dist/`, at `/`, which the window and the tray open.
  `/next/` is gone, and so is `web/legacy/index.html`, the old one-file
  page.
- New since the Battery section: Lighting, Settings with the statistics
  strip and the log pane, the firmware gate, Fans, the Cooling dock and
  Performance. The three that make profiles share one editing kit
  (`web/src/lib/edit/`): the curve chart, the bar at the foot, the
  right-click menu and the name prompt.
- A window that's mid-edit no longer reloads under you when a new build
  is installed: a banner offers the reload, and it happens on its own
  once nothing is unsaved.
- What the page's computations do is tested by vitest beside them; the
  old page's Python string checks go, and what a card must say (the
  charge threshold's three facts, the coulomb banner) is checked on the
  new sources by `tests/ui/test_page_wording.py`.
- Lighting names what drives each light rather than a chip, shows colour
  swatches only for effects that take a colour, and reads the chin bar's
  speed back the right way round. The dock's limits all come from its
  status rather than the page.

### The Battery section moves to Svelte

- The new page (`/next/`) has the Battery section: Power Saver, the
  lights on battery, the charging mode, the threshold, volts per cell,
  the live figures and charge estimation. It follows the daemon's stream,
  so it changes when you unplug, without polling.
- The charging mode buttons use the machine's own names and limits from
  `/api/status`, where the old page had a list of its own. A machine
  without charging modes says why, in the server's words.
- The old page's Cycles row is gone: the daemon never reported cycles.
- One slider, `lib/controls/Range.svelte`, for every section that needs
  one. It never rewrites its own value while dragged, so WebKit still
  sends the change when you let go.
- A section opened after the stream connected now loads its own parts
  right away. System waited for the next change before.

### The machine's own presets hold the CPU to limits of their own

- A mode in `config/` can give its built-in preset CPU limits
  (`cpu_power` under the mode in core.yaml); the loader checks they name
  every limit, sit in its range and never fall below an earlier one.
- On the G2 they're what each mode's firmware does on its own (measured
  2026-12-15): Office 45 W sustained and short, Balanced 85 W, and Beast
  145 W sustained and 160 W short. Until now the built-ins left the CPU
  to the firmware, and the page drew their sliders at the top of the
  range.
- The G2's short limit goes to 160 W. It stopped at 145 W because only
  lowering had been measured, but Beast's own firmware already bursts to
  about 158 W (2026-12-15), so 160 W asks for what the mode does itself.
- The Performance page: a built-in preset's Override switches, sliders
  and tools are read-only, and say to add a preset of your own to change
  them. A preset of your own that leaves the CPU to the system starts its
  sliders at what its mode's built-in holds.

### The HYDROC-16 G1 is supported again, untested

- The G1 has a class again (`vendors/brands/eluktronics/hydroc16/g1.py`).
  Nobody here has a G1 any more, so it hasn't been run on one: `config/`
  marks it `untested` rather than `refused`, `/api/status` reports why
  (`machine.untested`), and the page says so in a banner. The README and
  the Eluktronics README carry the warning.
- What returns, with labels and ranges from the G1's YAML: the modes, each
  with its own fan tables written first, as Control Center does; PL1, PL2
  and PL4 (`cpu_power`, behind the custom latch, armed afresh on each
  write); the throttle offset (`cpu_temp_limit`, 1-63 °C, read back from
  the CPU); the GPU's cTGP offset, 0-25 W through uniwill-laptop's
  `ctgp_offset`; fan curves, fan boost and the graphics mode.
- The G1's driver file is in `patches/brands/eluktronics/`, with the
  features its old driver ran with.
- One schema for every variant: each capability block is what the page
  shows (labels, descriptions, ranges) plus `via:`, the route that sets
  it, and the routes' code is the chassis's. The G2's YAML moved to it.
- The CPU's temperature limit is a capability of its own, with a hands-off
  "system" state like the other power groups. The G1-only titlebar chips,
  latch switch and TCC card are gone: the CPU card draws them from what
  the machine describes.
- The old G1 Custom presets (`defaults.presets`) don't return: a preset of
  your own is a mode with your own CPU and GPU power.

### The window no longer freezes

- Start waited for the password prompt on the window's own thread, for up
  to 90 s, and Repair for the whole rebuild, up to 15 minutes; the window
  showed as not responding. Both now run in the background, as does the
  second-long health check behind the "not running" page.
- The daemon's service is asked of systemd over D-Bus, so it is found
  wherever the distribution keeps its units.
- What the window asks pkexec to run as root is root's alone: pkexec, make,
  systemctl and python3 are taken from the system's directories and refused
  if anyone else can change them. Before, `make` came from your PATH and the
  daemon's fallback start used the window's own interpreter, which may be a
  virtualenv you can edit; it now runs the system python3 with `-P`, as the
  unit does.
- `desktop/window.py` is a package, `desktop/window/`, one concept a module.
  33 of its tests had been skipped since the split, importing a module that
  had moved; they run again.
- Measured on a G2 and left alone: trimming WebKit's features, another GTK
  renderer, and stopping the page while minimized. None saved memory or
  more than a percent of one core. A fresh window is about 170 MB with its
  WebKit processes.

### One event stream for every client

- `GET /api/events` tells every client what it used to ask for on a timer:
  the readings, at the interval picked in Settings; the figures a client
  names (`?stats=`); and which parts of the machine changed, so a client
  fetches only those again. A change made anywhere (the page, the tray, the
  profile button, the hardware no longer holding what was set) reaches
  every open window at once.
- It is FastAPI's own Server-Sent Events, typed in the schema, so the
  generated TypeScript and Python clients read it as a union of three
  records.
- The page (both the new one and the old), the tray, the window and the DMS
  widget read it; none polls. The tray and the window use libsoup 3, which
  comes with WebKitGTK 6. The widget needs `curl`, and loses its own
  refresh setting: the daemon sets the pace for every client.
- The tray's icon folder pointed at a place the split had moved.

### The page moves to Svelte and TypeScript

- `web/` is now a Svelte 5 + TypeScript project. `vite build` turns it into
  plain files in `web/dist/`, which the daemon serves at `/next/`: still one
  server, and node is needed only to build. `make web` type-checks, lints
  and builds it as you (`make install` runs it first); `dist/` is committed
  and the suite fails if it's older than its sources.
- The old page moved to `web/legacy/` and is still the one at `/`. Sections
  move over one at a time; the app's frame and the Overview are first, then
  System.
- System's switches come from the machine: `/api/status` lists them with
  their labels and which ones the driver won't have on together (Boot on AC
  and USB power share on a G2), so the page has no list of its own and
  turning one on turns the other off in the same write.
- The page's logic has tests: Vitest runs `*.test.ts` in `npm run verify`.
- The lint rules hold AGENTS.md's practices where a tool can: function and
  file length, parameter count, complexity, explicit types, no implicit
  globals. `web/README.md` explains how the pieces work.

### Power Saver says why the RTX is awake

- The warning named every process holding the RTX open, even when none of
  them was the reason. It now gives the first cause that applies: the
  NVIDIA driver has runtime D3 off, so the RTX can't sleep at all (the
  case on the G2 with driver 620, which reports "Disabled by default"); a
  display is lit on one of the RTX's own outputs; or, failing both, what
  holds it open.
- How long it has been awake counts from boot when it has never slept,
  rather than from the first time the page looked (it said 112 min after
  34 h), and long spells read in hours.

### The interfaces split by language: web/, desktop/, api/

- `ui/` is gone. `web/` holds the page the daemon serves and its
  TypeScript client (`web/client/`); `desktop/` holds the window
  (`window.py`, once `ui/app/desktop.py`), the tray (`desktop/tray/`), the
  shell plugins and the icon, and its Python client (`desktop/client/`);
  `api/` holds the OpenAPI document and the generator that makes both
  clients. No tree mixes Python and TypeScript.
- The launchers run `python -m desktop` and `python -m desktop.tray`.
  `make install` rewrites them, so a tray still running from before needs
  restarting once.

### API clients generated from the daemon's routes

- `api/openapi.json` is the daemon's API as an OpenAPI document, built
  from the routers by `engine/server/schema.py`. Two clients are generated
  from it: TypeScript (`web/client/src`, @hey-api/openapi-ts) and Python
  (`desktop/client/openchassis_client`, openapi-python-client). Both generators
  are pinned, by `web/client/package-lock.json` and uv's `clients` group.
- `make clients` regenerates them when the routes changed, and does nothing
  when they didn't. `make install` runs it first, as you: under `sudo` it
  hands back to the user sudo came from, as the generators come from npm
  and PyPI. A bundle, or a checkout without uv, uses the clients it has.
- Operations are named by part of the machine, then function
  (`battery_set_lighting`), and the token is stated as a security scheme on
  every POST and on the guarded GETs.
- Nothing uses the clients yet: the page, the tray and the DMS widget keep
  their own requests until they move to them.

### Every request and reply a typed model

- Each route takes and gives a pydantic model (`engine/server/models/`), so
  the schema and both clients name every field; nothing is a bare object
  or a list of lists. A test fails on any schema part left untyped.
- Requests are strict: a key a route doesn't take, or a value of the wrong
  type, is refused with 400 and `bad request: <field>: <why>`, and nothing
  is sent to the machine.
- Failures have one shape, `{ok: false, error}` (with `token` or `held`
  where they apply), stated on every route. An unknown or refused preset or
  native mode is now a 400, no longer a 200 with `ok: false`.
- Wire shapes that changed:
  - the machine's toggles (`fn_lock`, `super_key_enable`, …) are under
    `toggles` in the state, the profile and the settings `/api/apply`
    takes; telemetry's sensor readings are under `sensors`;
  - a fan point is `{up_c, down_c, duty}`, a dock step `{temp_c, duty}` or
    `{temp_c, mode}`, the dock's `fan_range` `{min, max}`, a drift
    `{desired, actual}`;
  - `/api/fan` gives the curves in force under `curves` (by fan), no longer
    beside the rest;
  - `/api/state`'s profile holds the settings only: presets, fan and dock
    profiles are at their own routes;
  - the log stream states its events (`seq, t, level, name, msg, run`).
- `POST /api/profile` is gone: `/api/apply` with `persist` does it.
- The `{op}` routes are one route each, at the same URLs: `/api/presets/`
  `save|rename|delete|activate|on-power`, `/api/fan/profiles/`
  `save|rename|delete`, `/api/lpp/profiles/save|rename|delete`.
- The page converts at one boundary (`fromWire`/`toWire`), so its editors
  are unchanged; the DMS widget reads the new shapes, and drives the fans
  by `fan_curve_system`.
- The fans page no longer throws on its first render, before the fans are
  read; the GPU, locks, ICC and battery-lighting cards were left unbound
  until the next one.

### No display colour modes

- The display colour modes (Standard, Gaming, Video, Read, Custom) are
  gone: the System page's card, `openchassis display`, `/api/display`, and the
  `openchassis-display` user service that held Hyprland's colour matrix for
  them. They worked only under Hyprland. The panel's factory colour
  profile (`openchassis icc`) stays.
- An earlier install's `/etc/systemd/user/openchassis-display.service` isn't
  removed: `sudo rm` it if it's there.

### Settings kept in SQLite, not loose JSON files

- What the service keeps is in one SQLite file, `/var/lib/openchassis/openchassis.db`:
  the profile (was `/etc/openchassis/profile.json`), the dock's state (was
  `/etc/openchassis/lpp.json`), the firmware the owner accepted and the last
  capture taken at boot (were beside it in `/var/lib/openchassis`). What each
  user keeps is in `~/.local/state/openchassis/user.db` (`$XDG_STATE_HOME`):
  the tray's figures (were in `~/.config/openchassis`). The page's layout stays in the browser.
- The old files aren't read: the service starts from the defaults. Take
  your profile in once with
  `sudo openchassis profile import /etc/openchassis/profile.json`, then
  `sudo openchassis apply`. The dock's state, the tray's figures and the
  display's modes start afresh.
- Every change to the profile is one transaction: a preset saved from the
  page while the power source changed no longer loses one of the two.
- Users read the machine's file without writing to it, so `openchassis drift`,
  `openchassis locks` and `openchassis profile export` work without root.
- **`openchassis profile export [FILE]`** and **`openchassis profile import FILE`**:
  the profile as JSON, for a backup or to edit by hand, since it's no
  longer a file. Import needs root; `openchassis apply` puts it in force.
- `write-default-profile` and `--profile FILE` work as before; with
  `--profile` a command reads or writes that JSON file, not the store.

### The built-in profiles are shown read-only

- The machine's own fan profiles (Quiet, Cool) show their curves without
  handles to drag or a hysteresis slider: what the hysteresis is, as text.
  Before, they could be dragged and only Save refused.
- The dock's System profile shows a tag for its fan and pump, not a
  System/Custom switch that looked pressable and did nothing.
- Built-ins look apart from your own in the profile pickers: blue, with a
  dashed edge (solid once picked), and a tooltip saying they're read-only.
  Their curves are drawn in the same blue; your own stay green.
- To change one, right-click it and add a profile of your own from it.

### Older settings are no longer upgraded

- A saved profile is read as it is. What earlier versions upgraded at
  start is gone: `cpu_power_limit` renamed `cpu_pl1`, fan profiles shared
  across coolings, presets without their cooling's settings (flat
  `cpu_power_w` / `gpu_ctgp_offset`), and one tool a part (`cpu_tool`,
  or `cpu_script` before it) rather than a list. A profile saved by this
  year's versions is already in the current shape.
- The dock's state is its curves: a fixed fan and pump (LibreLPP's
  `state.json`, or this app's before curves) is not read.

### GPU power among the figures

- **GPU · Power**, the card's draw in W (nvidia-smi's, as the Overview
  graph has it), beside the CPU's in the Statistics pane, the tray's
  tooltip and Show stats. Like the GPU's other figures it's read only
  when picked, and shows "asleep" while the card sleeps.

### The command line on Typer

- `python3 -m engine.cli` is now a package, `engine/cli/`, built on
  [Typer](https://typer.tiangolo.com/): a module per concept (the
  hardware's state and apply, the doctor, the lock keys, the panel's
  colour profile). The commands, their options,
  messages and exit statuses are as before; `--help` now works on each,
  and a mistyped command, option or choice exits 2 with Typer's message.
- The saved profile moved to `engine/core/profile_store.py` and the
  doctor's checks to `engine/support/health.py`, so the service, the
  window and the installer no longer import the command line.
- **New dependency:** Typer, for root. The installer checks it and names
  the package (`python3-typer` on Fedora and openSUSE, `python-typer` on
  Arch). The service, the window and the tray don't need it.

### The tray: the figures in its menu; Set preset no longer left greyed

- **Show stats** in the tray's menu lists the figures as they read, a
  section at a time (`CPU · Temp: 56 °C`), changing while the menu is
  open; **Choose stats**, under them, holds the checkmarks that pick them
  and the tooltip's. The values are sent to the panel as property
  updates, so an open menu is never rebuilt under the pointer.
- Set preset stayed greyed after the service restarted (an install
  restarts it), and a mode greyed on battery stayed greyed on the power
  brick: Plasma, refreshing a menu, sets only the properties it is sent,
  and an entry enabled again was sent without `enabled` (true being the
  default). It's always sent now.
- Set preset then opened no submenu: Plasma makes an entry's submenu only
  when it first sees the entry's id, and Set preset kept its id from when
  the service was down and it had nothing under it. A menu whose shape
  changes now comes under ids never used before, so Plasma makes every
  entry, and its submenu, afresh.
- In Set preset, each mode's own settings read **Default**, first, not the
  mode's name again (🍃 Office ▸ Default, 🍃 Low Power).
- Setting a preset from the tray said "Preset not put in force — the
  service isn't running" though it had been: a preset (the mode, its fan
  tables) takes about 8 s, and the tray gave up at 3. It now waits up to
  30 s for a write, and one with no answer in time says just that.

### The battery between the EC's reports

- The EC reports the battery's charge in whole percent (64 mAh on the
  HYDROC-16 G2), about two minutes apart at 2 A, while the current it
  reports holds still. The service now takes each step it reports as a
  sample of the rate (the step over the time since the last), averages
  them (an exponential moving average over up to 5), and carries the
  charge forward at that rate between steps, never more than a step from
  what the EC says. Until two steps have been seen, and again after
  plugging in or unplugging, the rate is the EC's own current.
- The Battery page, Charge Estimation Samples: how many steps the rate is
  averaged over, 1 to 50 (`config/app.yaml` `battery_estimate`), 5 until
  one is picked. Fewer follow a change of load sooner; more are steadier.
  Kept in the profile (`POST /api/charge-estimate`), in force at once.
- The Statistics pane and the tray show the rate as `+31.05 Wh/h, +0.52
  Wh/m`, the charge as `57 % (56.47 Wh/99.07 Wh)` (two decimals), and the
  time to full or empty from both. `/api/telemetry` serves the estimate
  (`est_charge_mah`, `est_rate_ma`, `est_samples`).

### OpenChassis in the panel's tray; Apply now

- A tray icon, the app's droplet, shows the live figures when the pointer
  rests on it, one line per section, under the preset running. A click
  opens its menu: **Open OpenChassis**; the preset running (read only);
  **Set preset**, a submenu per mode with its presets, a mode the firmware
  refuses on the power source in use greyed with why; **Show stats**, the figures live, and under it **Choose stats**, a
  checkmark per figure, kept in `~/.config/openchassis/tray.json` (by default
  all but the GPU's, which can keep a sleeping dGPU awake). It's put in
  the panel at each login (`/etc/xdg/autostart`) and when the window
  opens, one per session. It needs PyGObject and a panel that hosts
  StatusNotifierItems: KDE Plasma, Xfce, LXQt, Cinnamon, Budgie, waybar,
  or GNOME with the AppIndicator extension.
- A preset set from the tray, like one applied in the app, stays in force
  until an event set to put another in force happens: a power source with
  a preset named for it, or the profile button. It's logged as chosen
  from the tray.
- On Performance, Apply is **Apply now**, and its tooltip names the events
  set to replace what it puts in force.
- The figures are formatted once, by the service (`GET /api/stats`, and
  `GET /api/stats/catalog` for the list): the window's pane and the tray
  show the same text. `GET /api/presets` says the power source in use.

### A Statistics pane; how often the figures are read

- Settings has a Statistics pane: a strip of live figures above or below
  every page, each of which can be turned off. The CPU's clock,
  temperature, load and package power; the GPU's core and memory clocks,
  load and temperature; the CPU and GPU fans' duty; the cooler's fan and
  pump; the power source, the battery's rate in or out, its charge (as
  `63 % (62.42 Wh/99.07 Wh)`, mAh at the pack's design voltage), and the
  time to empty while it drains or to full while it charges. Full is
  where charging stops (the charge threshold, where there is one), as the
  current flowing now would take it. The cooler's figures are what the
  service last set it to, as it reports nothing back. Each section is a
  box, in a colour of its own if picked. The pane, its place, its figures
  and colours are kept per window, as the log pane is.
- Settings also sets how often the figures are read, the EC's and the
  kernel's each on its own (`POST /api/monitoring`, kept in the profile),
  within bounds in `config/app.yaml` (`monitoring`). The EC can't go below
  500 ms, as its reads have starved the fan loop before; the kernel's
  (CPU load, clock and power, and the GPU's) can go to 250 ms. The window
  asks at the faster of the two, the graphs span 60 readings, and the
  service reads each source no more often than its interval, however many
  windows ask.

### Fixed: a page failing as the power changed

- Plugging in or unplugging could make a page fail with `profile.json:
  Expecting value`: the service emptied the profile before writing it
  again, and a page reading it at that moment found nothing. The profile,
  and every other file the service keeps, is now written beside itself
  and moved into place, so a read finds the old file or the new one.

### USB-C a power source of its own; modes the firmware refuses off the brick

- A USB-C supply is now a power source of its own, `USB-C`, beside `AC`
  (the brick) and `Battery`, with a preset of its own on the System page.
  It counts only while it powers the machine: a dock that offers power
  while the battery drains (one giving too little) is battery. Before, any
  USB-C supply online counted as mains, so a dock on a draining battery
  put the mains preset in force.
- On battery, the firmware ignores Beast and Balanced: the mode in force
  stays (measured on the HYDROC-16 G2). A preset of either is now refused
  there before anything is written, with why, and the Presets page greys
  Apply with the reason as its tooltip. Neither can be named for battery
  on the System page, and the performance button passes them by. Which
  modes a power source refuses is in the machine's config
  (`modes.<id>.refused_on`). USB-C hasn't been measured, so it takes all.

### Fans: System among the profiles

- The Fans page lists `System` first among the profiles, and shows it when
  the fans are the system's, where before it showed no chart at all. Its
  charts are read-only: the firmware doesn't say what curve it follows, so
  there is none to draw, only a ring where it has the fans now. The least
  duty a profile may ask for isn't shaded on them, as it isn't the
  firmware's. Every other profile can still be picked and changed, whatever
  is in force.

### Mains and battery: followed across restarts, and logged

- Plugged in or unplugged while the machine was off (or the service
  stopped), the preset named for the source it starts on is now put in
  force at start. Before, only a change seen while running was followed.
- The service's log (`journalctl -u openchassis-server`) now says why each
  preset was put in force, and which one it replaced: `preset fast ->
  user-cool (air): power ac -> battery (kernel: change ADP1, change BAT0)`.
  A power or cooling change says what told the service of it (the
  kernel's messages, waking from sleep, start), going to sleep is logged,
  and a change of source with no preset named for it says so. With
  `--verbose`, each kernel message read, and each read that found nothing
  changed, too.

### Other tools for the CPU and GPU, in a preset

- The Performance page's **CPU** card, and a **GPU** card in place of
  "GPU power" (with **Power** as one of its sections), each open with **Run
  tools**, where the app has a tool for that part. **+** adds a tool: pick
  one of the tools the app runs and give its arguments, for what the app
  has no control of, e.g. `profile set Gaming` for LACT. **−** beside it
  removes it. Up to 8 a part, run in order.
- The tools are listed in `config/app.yaml`, by part: LACT for the GPU
  (run as `lact cli …`), none yet for the CPU. A tool is offered only once
  it's installed where only root can change it.
- A preset's tools run each time it's put in force, at boot and on waking:
  after the mode, and before the app's own overrides, which have the last
  word. They run as root, by the service, and never through a shell.
- A tool that fails, or runs past a minute, is reported like any setting
  that didn't take, and stays in the preset to run again. A red **!**
  beside its arguments says so; hovered, it shows what the tool printed,
  until the arguments change. Everything it printed is in the service's
  log (`journalctl -u openchassis-server`).

### Presets choose the fans and the dock; fan and dock profiles

- Air and water each have their own fan profiles: the Fans page shows one
  cooling's at a time, and a profile made for water isn't offered on air.
- The cooling dock has profiles too, a fan curve and a pump curve each
  (either the dock's own), on the Cooling Dock page. **System** leaves both
  to the dock.
- A preset now says which fan profile it uses in each cooling, and on the
  dock which dock profile. Putting the preset in force, or the cooling
  changing under it, puts them in force with it. The built-in presets leave
  the fans and the dock to the system.
- The Fans and Cooling Dock pages save profiles; they no longer apply one.
  Saving the profile in force writes it at once, and a button opens the one
  the running preset uses, so a change can be watched as it's made.
- A profile a preset uses can't be deleted (the error names the preset),
  and renaming one renames it in the presets.
- Your profile is upgraded the first time the daemon starts: each fan
  profile becomes one per cooling under the same name, each preset takes
  the fan profile you'd chosen for its cooling, and dock curves you'd set
  become a dock profile **Saved**, used by your presets on the dock.

### The daemon on FastAPI

`openchassis-server` is rewritten on FastAPI and uvicorn: `engine/server/`, a
package, in place of one 1500-line module of module globals and two
if-chains of routes. It needs `python3-fastapi` and `python3-uvicorn` (on
Arch `python-fastapi` and `python-uvicorn`); `make install` says so if
they're missing.

- One `Daemon` holds the hardware, the saved profile and the services; the
  routes, a module per part of the machine, are thin over them. Presets
  (`engine/performance/service.py`) and Power Saver with battery lighting
  (`engine/battery/watcher.py`) are services of their own, as the fans were.
- Every route runs behind the same guard (Host and Origin, the app's token,
  the firmware gate), checked ahead of the route, so none can be added
  without it.
- A POST body must say it's JSON, so a page elsewhere can't post a form to
  the daemon; one that isn't what the route takes is a 400 saying what was
  wrong, rather than a 500 or a silent default.
- The routes and the replies the app sees are unchanged.
- Every request is refused unless its Host is the daemon's own, readings
  and the page included: before, only POSTs and the log stream were, so a
  page on a name rebound to 127.0.0.1 could read the machine's status.

### CPU frequency sliders: a change is kept in the app's window

- Dragging the Highest or Lowest frequency slider in the app's window made
  no draft: Undo, Save and Apply stayed greyed, and the slider went back at
  the next refresh. The slider rewrote its own value as it moved, and the
  window's engine (WebKitGTK) then fires no change on release. The values
  are now snapped where they're read, and the slider is left alone.

### Presets and fan profiles: pick, change, then Undo, Save or Apply

- Changing the running preset's settings went straight to the machine, so
  there was nothing to save it to ("Save to" never showed). Now a click on
  any preset, the running one too, picks it to show; a change is a draft of
  it, and nothing is written until **Apply**.
- A bar at the foot of the Performance and Fans pages has **Undo**, **Save**
  (into one of your own) and **Apply** (in force, saved or not; on Fans, in
  another cooling, the profile chosen for it). A button that can't be used
  says why when hovered.
- Right-click a preset or fan profile, or press the menu key on one, to
  **Add** one (a preset to its mode, everything left to the system; a fan
  profile from its curves), or to **Rename** or **Delete** one of your own.
  The per-row apply buttons, the name box and its buttons are gone.
- Picking a fan profile no longer puts it in force: Apply does.

### The CPU's frequency range

- The Performance page's **CPU** card has two sections, **Frequencies** and
  **Power**, each with an **Override** switch: off leaves it to the
  system and writes nothing; on puts the values shown in force. The GPU
  power switch reads the same way now.
- Frequencies sets the highest and lowest clock any core may run, within
  what the CPU reports (1.22-5.46 GHz on the G2's 9955HX3D). It goes
  through the kernel's cpufreq, so it works on any machine with a cpufreq
  driver, identified or not by its EC.
- A preset carries the range like CPU and GPU power, once per cooling; the
  built-in presets leave it to the system. A range moved by other software
  shows as drift, and the kernel restores the full range at every boot, so
  it's set again from the profile.

### The cooling dock's effects run on both its lights

- On the LCT22002 (the G2's dock), an effect ran on one of the dock's two
  lights while the other only took the colour. That dock has a second light
  layer; an effect is now sent on both. Spiral, Rotating rainbow and Fast
  colour wave, which only that layer runs, are offered on it too.
- OpenChassis's keepalive switched that layer off every 30 s: it now asks
  the flow meter instead, which also keeps the flow reading fresh.
- The dock's unit is read from what it advertises (BlueZ) on connect and
  kept with its address; an LCT21001 is sent the first layer alone.

### The cooling dock's light, on the Lighting page

- A **Cooling dock** card on the Lighting page sets the dock's light:
  System (left as the dock sets it on connect, nothing sent), Static,
  Breathe, Rainbow, Breathe rainbow, or Off, with a colour for the effects
  that take one. It's kept in /etc/openchassis/lpp.json and sent again on every
  connect, so it can be set while the dock is away.
- The effects are the family's `dock.light` in config/, documented for this
  dock by watercooler-manager and Uniwill Control Utility; not yet
  confirmed on hardware.

### `make install` no longer leaves the old server running on new files

- A running openchassis-server is restarted as soon as the new copy is in
  /opt/openchassis, not only at the end. In between, while the driver
  builds (minutes, with DKMS), the old server read the new config with
  its old code: after the variants became a list, every request failed
  with `'list' object has no attribute 'items'` until the final restart.
  A server that isn't running is left alone, and a restart the same boot
  applies no settings again.

### One model, more than one build

- A family file's `variants:` is a list. Each entry names its model, the
  makers of its CPU and GPU, and the CPU and GPU models that share its
  data (`model`, `cpu_vendor`, `cpu_models`, `gpu_vendor`, `gpu_models`),
  the measured ones first. A build whose data differs, an Intel and an
  AMD one of a model say, is an entry of its own; no machine may fit two.
  The key names the first models: the G2's is now
  `eluktronics/hydroc-16/g2-amd-ryzen_9955hx3d-nvidia-rtx_5090`, and its
  driver file is named after it.
- The machine is identified by its CPU and GPU as well as DMI: the CPU's
  name in /proc/cpuinfo and the discrete GPU's in the PCI ID list must
  hold the words of one of the entry's models. A discrete GPU the
  graphics mode has hidden isn't checked.
- The firmware question (Ignore, Ignore Once, Exit) is keyed by the
  variant, so a saved Ignore is asked again once.

### A stopped dock pump may run until 75 °C

- A pump curve may now hold the pump off up to 75 °C (was 60 °C).
- The Cooling dock page checks the rule as the curve is dragged: a
  curve that keeps the pump off past 75 °C, or ends on Off, shows a red
  warning saying why, and Apply stays disabled until it's fixed. Before,
  it was only refused after Apply was pressed.

### Saving a fan profile, and one for each cooling

- **Save** saves to the profile selected: edit one of yours, in force or
  not, and Save keeps the edit in it. It used to take typing the same
  name again, since the page forgot which profile the curves came from
  as soon as a point moved. A name is optional: typed, Save makes a new
  profile, and refuses a name already taken. Quiet and Cool are the
  machine's own: an edit to them saves only under a new name.
- Each cooling has its own profile. On Air, open the Water view and pick
  one: it goes in force when the dock comes, with its Water curves, and
  nothing is written until then. The same the other way round. Before,
  the profile running on one cooling was the one used on the other.
- The Fans page's messages ("saved …", "failed: …") stay up. The page
  redraws whenever the fans' state moves, which wiped them within a
  fraction of a second.

### No charging modes on the HYDROC-16 G2

- The G2's charging modes (Long haul, Balanced, Stationary) don't stop
  charging short of full, so they're no longer offered there. Measured
  2026-12-17: Balanced charged from 69 % to 100 % twice, and Stationary
  charged on past 60 % at an unchanged 2.0 A. The firmware keeps the
  setting (the mode register follows it) but doesn't act on it.
- The Battery page says so in place of the mode buttons; the overview and
  the DMS widget leave them out. A mode saved earlier is neither written
  nor reported as drift.
- A machine's config can now list `withheld` capabilities: ones the driver
  or the kernel offers that its firmware ignores, each with why.
  `/api/status` reports them as unavailable, with that reason.
- Where a machine's config gives `charge_limits`, `/api/status` lists each
  of its `charge_modes` with its `limit_pct` (null where config gives none).

### The cooling dock can be disconnected

- **Disconnect** on the Cooling dock page lets the dock go: out of fill
  mode, a pump a curve stopped started again, then the Bluetooth link
  dropped. The machine is then on air, and the presets and fan profiles
  follow as when the dock is unplugged.
- It stays disconnected, across a restart of the service too, until
  **Connect** (Reconnect before) is pressed.
- The page's connect and disconnect messages now show; they had nowhere to go.
- The Cooling dock page stays in the side bar while the dock is
  disconnected: its fan, pump and fill controls are greyed out until a
  connect succeeds. It used to disappear, taking Connect with it.

### The keyboard has Static and Off

- **Static**: one colour on every key, any colour (the effects keep to the
  keyboard's 8-colour palette), at the brightness set, with the same
  white balance and save-to-keyboard switches as Per-key.
- **Off**: every key dark. It stays dark on battery and after sleep until
  another lighting is picked.
- A colour typed into a hex field and then Apply clicked straight away
  now applies; the field's change used to redraw the page under the click.

### Graphs on the Overview, each on or off

- The Overview draws the last minute of any of: CPU package power, CPU
  frequency, CPU load, CPU temperature, GPU power, GPU core frequency, GPU
  memory frequency and GPU core load. Pick them above the graphs; the
  choice is kept. Tiles sit two across where the window has room, one
  where it doesn't, in whichever chart style is chosen.
- The CPU's figures come from the kernel (/proc/stat, cpufreq). The GPU's
  come from nvidia-smi, and only while its runtime power management has it
  awake: asking a sleeping GPU would wake it. They're read only while one
  of its graphs is on the Overview.

### The presets on AC and battery are on the System page

- The menus naming a preset for AC and one for battery moved from the
  Battery page to System, beside the other things the machine does on its
  own.

### Fan profiles have curves for air and for the dock

- Each of your fan profiles has its own CPU and GPU curves for each
  cooling: air, and the dock's (water). The Fans page has a cooling switch.
  The cooling in force works as before. The other cooling shows the
  profile's curves there, to change and save; they aren't written to the
  fans until that cooling is in force.
- When the dock connects or disconnects, the profile running moves to its
  curves for the new cooling, from the same event the presets follow.
  Curves that match no profile, and fans left to the system, are left alone.
- A profile saved before this has the same curves in every cooling, until
  you change one. The machine's own profiles are the same in every cooling.

### The window starts from a shell with a Python venv active

- The `openchassis` launcher ran whichever `python3` came first on the
  PATH. With a venv ahead of the system's, that Python has no GTK, and the
  window failed with "No module named 'gi'". It now runs `/usr/bin/python3`,
  the one the installer checks and the services run on.
  Run `sudo make install` again to rewrite the launcher.

### Nothing runs on unmeasured firmware until you say so

- When the EC's or the BIOS's version is outside what the machine's data
  was measured on, the service holds and the app asks: **Ignore** (runs on
  this firmware from now on, and you take responsibility for what it
  writes), **Ignore Once** (until the service restarts) or **Exit**.
  Nothing is put back at boot and nothing is written until you answer.
- On a machine no config matches, the app says the device isn't supported
  and closes. When it couldn't tell (a broken config, or the chassis not
  readable yet), it says what went wrong and offers Try again instead.
- `openchassis apply` refuses while the service is held.

### Firmware versions by range, the EC and BIOS apart

- A machine's data is now split by the firmware that owns it: the EC's
  (registers, modes, fan tables, GPU power) and the BIOS's (GPU mode, CPU
  power). Each is checked against its own firmware version, so a BIOS
  update no longer marks the EC's data unverified, and the other way round.
- Each part lists the versions it was measured on as a range,
  `versions: [min, max]` (one version for an exact match, -1 for no limit),
  compared as versions: 1.9 is below 1.50. Patches for other versions are
  per part, each with its own range; ranges may not overlap.
- A model that can't be checked says why, in `refused:`. The G1's uncertain
  BIOS is now the range N.1.09ELUK to N.1.11ELU08.
- **New dependency: natsort,** for the version comparison. The installer
  names it in your distribution's package manager's terms when it's
  missing (Fedora: `python3-natsort`, Arch: `python-natsort`, openSUSE:
  `python3-natsort`).

### The Fans page no longer waits on the machine

- The server reads the fan curves in the background when it starts and
  after sleep, and keeps them. After that, opening the Fans page costs five
  EC reads instead of about a hundred. Other pages never wait on the curves.
- While the curves are being read or written, the Fans page says so, and
  the rest of the app keeps working. A profile you click shows as chosen at
  once. Writing the curves still takes a few seconds: that is the measured
  write protocol, one verified byte at a time.

### The G2's CPU and GPU fan curves

- **Fans → Custom now works on the G2.** The CPU and GPU fans each follow
  their own curve, 3–11 points of 25–100 %, edited on the Fans page. Two
  curves come with it, **Quiet** and **Cool**, and you can save your own.
  **System** hands both fans back to the firmware.
- This was measured on the machine with a reversible write test first
  (2026-12-16). The fans followed two tables in turn and went back to the
  firmware when the test released them.
- The EC needs 0x0727 bit 6, the latch the GPU's power uses, to keep the GPU
  fan on its table; without it the GPU fan stopped. The fans and the GPU's
  power now share the latch: handing either back leaves it set while the
  other holds it.
- The fans follow the EC's own temperatures, which read a few degrees above
  the ones shown (the GPU's by about 7 °C). The Fans page says so.
- Putting a curve in force takes a few seconds: every byte of the tables is
  read back after it's written.
- **Modes work with the fan curves in force** (measured 2026-12-17). Each
  of the three took at once, and the curves, the switch and the latch all
  stayed; the fans never left their curve. After a mode the app only
  pulses the EC's re-read edge, writing no table byte.
- The banner saying only the G2's modes are written is gone. Its power
  limits, fan boost and fan curves are written too.

### Root runs a root-owned copy, in /opt

- **`make install` deploys first.** The checkout's tracked files are copied
  to `/opt/openchassis`, owned by root, writable by nobody else, and the
  service, the display unit, the launcher, the menu entry, the shell plugins
  and doctor all run that copy. Before, root ran the checkout in your home:
  anything able to write there could change what root ran next. Update with
  `git pull && sudo make install`.
- The copy is staged beside the old one and swapped in by a rename, with a
  `build.json` so the version shown is the one deployed. Untracked files,
  symlinks and files you don't own are left out (and listed).
- The checkout is read through one handle opened without following a
  symlink, so swapping it mid-deploy changes nothing that is read.
- **Repair from the app works again**: it runs only from a tree that is
  root's alone, which the checkout never was.
- The version shown in a bundle comes from its `build.json` again; it was
  looked for one directory too deep since the package split.
- A systemd drop-in pointing `openchassis-server` at another tree is named by
  the installer.

### Settings: Show logs

- **Settings** in the nav, with one toggle for now: **Show logs** opens a pane
  right of the content with the daemon's log, live. It starts with the last
  5000 lines the daemon kept and adds each new one as it's written; search
  filters and highlights them. Warnings and errors are coloured, tracebacks
  kept whole. The setting is kept across windows.
- The pane's width is dragged by its left edge (arrow keys too once it's
  focused; a double-click resets it) and kept. Scrolling back stays put while
  new lines arrive; **Latest ↓**, or scrolling to the end, follows them again.
- The daemon keeps those lines in memory and streams them at
  `GET /api/logs/stream` (Server-Sent Events), gated like a POST: the app
  token and the Host/Origin check.

### Cooling dock: fill & bleed air, and its flow meter

- **Fill & bleed air** on the dock's page runs the dock's fill routine:
  the pump pulses at full duty for about a minute, the fan at 50 %, to push
  the air out of the loop. Cancel stops it; either way the dock leaves fill
  mode and the curves take over again. `POST /api/lpp/prime`.
- **The dock's flow meter is read.** `FE 31 05 <state> EF` is coolant
  flow (`02` flowing), not the pump's state as config/ had it. The page
  shows it, and each change goes to the journal. A dock that reports no
  flow for long shuts itself off: fill it.
- **Max (12 V) carries a warning.** It stays a pump step, but a pump curve
  that reaches it says so on the dock's page as you drag, and in the
  journal when it's set: the other tools for this pump leave 12 V out to
  spare it. A pump mode's `caution:` in config/ is the text.
- **The dock's link: each report once, each frame once.** After a
  reconnect every report from the dock arrived twice (the old connection's
  handler was still called); right after a connect the fan and pump were
  sent twice (the curves were followed in the middle of the connect
  sequence). Both fixed. The dock's other reports (its firmware version,
  frames not yet known) now go to the journal as `dock says:`.

### One service

- **`openchassis-server` is the one service, enabled at boot.** It applies the
  saved settings at boot and after every resume, serves the app, and holds
  the cooling dock's link, each a service inside the one process.
  `openchassis-apply`, `openchassis-resume` and `openchassis-lpp` are gone: `sudo make
  install` disables and removes them. Restart everything with
  `sudo systemctl restart openchassis-server`; a restart the same boot doesn't
  apply the settings again.
- **The dock's link can be turned off** with `OPENCHASSIS_LPP=off` in the
  server's environment (`sudo systemctl edit openchassis-server`), for a
  machine without one or another program driving it.
- `GET /api/services` says how each service is.

### Fan and pump curves, 30-100 °C

- **The dock's fan and pump each follow a curve of temperature, or are
  left to the system.** On the Cooling dock page each has a System/Custom
  switch. System sends nothing: the dock stays at what it's set to on
  connect (fan 60 %, pump medium) or at what other software tells it.
  Switching back to System sends that default once. Custom follows the
  hotter of the CPU and GPU, read every 2 s; the dock is only sent a new
  value when the curve calls for one.
- **The curve editor** covers 30-100 °C in whole degrees, with the fan in %
  and the pump in its four steps. Drag a point either way. A point stays
  between its neighbours, and moving one pushes the others out of its way
  so a hotter point is never slower. Double-click to add or remove a
  point (1-16). An edit is a draft until you Apply it. Each step's voltage
  shows once it's known (`volts:` per pump mode in config/); none is known
  yet.
- **Hysteresis per curve, 0-15 °C (3 by default).** A curve steps down
  only once the temperature has fallen that far below where it stepped
  up, so the fan doesn't hunt around a point.
- The fixed fan slider and pump buttons are gone; a flat curve does the
  same. A saved fixed fan and pump become flat curves, so the dock runs as
  it did. The curves are kept in `/etc/openchassis/lpp.json` and put back each
  time the dock connects, including when they were set while it wasn't.
- `POST /api/lpp/curves` (`{"fan": curve|null, "pump": curve|null}`, a
  curve being `{"points": [[°C, value], ...], "hysteresis_c": n}`)
  replaces `/api/lpp/set`. `/api/lpp` reports `fan_curve`, `pump_curve`,
  their defaults and limits, `pump_volts` and the temperature it follows.
- **The pump has an Off step**, measured on the dock: the pump frame with
  its "on" byte cleared. It's the pump's lowest step. A curve can use it
  only at its cool end and must start the pump again by 60 °C (75 °C since). A stopped pump is
  started again (medium) if the temperature can't be read or the service
  stops.
- **The machine's fan curves use the same editor**, 30-100 °C: points move
  across as well as up and down, and each fan has a hysteresis control
  (1-15 °C) that sets how far below each point's rise it falls back. Like
  the rest of fan control, this shows only where the machine's fan curves
  are supported. On the G2 they aren't yet.

### Told, not polling: events

- **Each package with something to react to has an `events.py`**. It holds
  a Watch: one piece of state, how to read it, and which kernel
  subsystems' messages can mean it changed. `engine/core/events.py` holds
  the pattern and the hub that waits for all of them: the kernel's uevent
  socket and logind's wake-from-sleep signal, on one asyncio thread, with
  nothing beyond the standard library.
- **`engine/battery/events.py`: mains or battery.** Power Saver and
  battery lighting now act when the kernel says a supply changed, instead
  of reading the supplies every 2 s. A wake from sleep comes from logind
  instead of a clock comparison. After a wake, the keyboard's lighting is
  retried as each USB or HID device comes back. Changing Power Saver
  applies it before the reply, instead of "within a tick".
- The one timer left is Power Saver's re-assert while it is engaged: a
  Wi-Fi reconnect resets power save and announces nothing. It runs only
  while Power Saver is engaged.
- **`engine/lpp/events.py`: the dock connected or not.** It watches the
  kernel's Bluetooth links, then asks BlueZ which device connected and the
  machine's dock adapter whether it's the dock. While the dock is
  connected the machine is on its cooling ("💧 Water", from the dock's
  data in config/), otherwise on "💨 Air". The LPP daemon recognises the
  dock by the same rule, `DockAdapter.is_dock()`.
- **Presets for Air and for Water.** Each of your presets keeps its CPU
  and GPU power for air cooling and for each cooling a peripheral brings.
  The dock connecting puts the running preset's Water settings in force,
  and it leaving puts its Air settings back. On the Performance page, a
  "Settings for" switch shows and edits either one; the one in force is
  marked "(now)", and the title and notification name it. Presets saved
  before this keep their settings as Air, and Water starts as a copy of
  them when you first save the preset again. `/api/presets` reports
  `cooling.now` and `cooling.kinds`, and each preset's `cooling` holds
  its settings per kind. `/api/presets/save` takes a `cooling` (which
  cooling's settings it sets) or `variants` (all of them).
- **A preset for AC and one for battery.** On the Battery page, a menu
  for each (the modes, each with a submenu of its default and your
  presets) names the preset that plugging in or unplugging puts in
  force, or "Keep what's running", the default, which leaves the preset
  alone.
  It's set with `POST /api/presets/on-power` and reported as `on_power`
  in every presets reply.
- `/api/battery-lighting` and `/api/power-saver` report the hub's state
  under `watcher.events`: what each Watch holds, and how many uevents and
  wakes it has seen.

### Presets belong to a mode, and each mode has one active

- **Each mode is a column** on the Performance page: its default, which
  can't be changed, and the presets you make from it. Saving what's
  running makes "a 🍃 Office preset", and a preset keeps its mode.
- **One preset per mode is active** (●), the default until you click
  another's dot. Active isn't applied.
- **Clicking a preset only shows it**: its settings load into the CPU and
  GPU cards, where a change edits the preset, not the machine, to save
  to it, save as a new one, or discard. Only its dark "apply" button puts
  it in force; the one running says "running" instead.
- **The performance button** steps through the modes, applying each one's
  active preset, instead of through every preset. The DMS widget offers
  the same three.
- Your presets are named with their mode's icon, "🍃 Quiet gaming",
  wherever one is shown: its column, the buttons that act on it, the
  notification and the window's title.
- API: `/api/presets` says `applied` where it said `active`, and each
  preset carries `active`; `POST /api/presets/activate {id}` chooses a
  mode's active preset without applying it.

### Each of the machine's modes has an icon

- **🚀 Beast, ⚖️ Balanced and 🍃 Office.** The icon is part of the name
  wherever a built-in preset is named: the Presets row, the "Preset
  🚀 Beast applied" notification, and "(🚀 Beast running)" in the window's
  title. Your own presets are named as you saved them. A machine's modes
  take an `icon` in its config (`config/schema/core.yaml`).

### Which preset is running, and the button steps through all of them

- **Fan boost moved to the Fans page**, at the top, with the rest of the
  fan settings. It still needs one of the machine's modes in force.

- **The performance button** (beside the power key) steps through every
  preset, the machine's own and then yours, left to right as the Presets
  row shows them. The setting that limited it to the machine's modes is
  gone. From Custom, a press moves on from the preset you last picked.
- **A desktop notification says "Preset X applied"** whenever a preset is
  put in force, by the button or the app. Pressing the button quickly
  replaces the popup rather than stacking them. If part of it didn't
  take, the notification says what.
- **The window shows the preset in force** beside the app's name and in
  its title bar: "OpenChassis (Beast running)". A button press shows
  there within a second.

### An open window picks up an update

- **The app window reloads itself** when the daemon starts serving a newer
  page. Before, a window left open across an update kept running the old
  page against the new daemon until you closed it: after the presets update
  it showed the old rows, and its clicks used the old routes.
- If you're in the middle of an edit (a fan curve, a preset name, the
  temperature limit), it waits, and a banner offers **Reload now**.

### Presets of your own, and named fan curves

- **One Presets row on the Performance page.** The machine's own modes
  (on a G2: Beast, Balanced, Office) are the built-in presets. Your own
  presets follow them in the same row.
  - A preset of yours is one of those modes, with your own CPU and GPU
    power, or either left to the system.
  - To make one, set the sliders, then **Save as preset…**. Your presets
    can be renamed and deleted; the built-in ones can't.
  - Settings that no preset matches show as **Custom, based on** the mode
    they run in. If you started from a preset of yours, **Update** saves
    the changes into it.
- **A built-in preset hands CPU and GPU power back to the system.** Before,
  picking a mode kept the power you'd set by hand.
- **Presets leave the fans and the cooling dock alone.** Fan curves and fan
  boost stay as you set them, and are put back after the mode changes.
- **The profile button walks the built-in presets** by default, or every
  preset (yours too) if you pick that on the Performance page.
- **Fan profiles on the Fans page.** You can save the curves you've drawn
  under a name, beside the machine's own curves. Picking one puts it in
  force.
  - A saved profile is checked against the machine's limits again each time
    it's read: one that no longer fits isn't offered.
  - On the G2, fan curves stay off until their write test passes.

### The daemon says what it's doing

- **Its log** (`journalctl -u openchassis-server`) **now has**:
  - At start: the build, whether it's root, the machine it identified (or
    why it couldn't) and each thing it can do, and the profile in use.
  - Every setting a change touched, old value to new, and the error for
    any that didn't take: from the app, a re-apply and the profile button.
  - Every change it refused, and why: no token, a stale one (reopen the
    window), or a request from another site.
  - The token: kept across a restart, written, or why it couldn't be.
  - The profile button and the background watchers, and anything that
    stopped them.
- **A second copy started by hand says why it can't run.** The service
  already has the port, so `sudo python3 -m engine.server` died with a bare
  socket traceback. It now names the running service and says to restart
  that one (`sudo systemctl restart openchassis-server`). It also starts nothing
  first, so it no longer rewrites the token on the way out.
- **A request that breaks gets a reply.** The app is told the error, and
  the log has the traceback. It used to get a closed connection and no
  reply, and an unreadable profile ended the request thread without a
  word.
- A window closing mid-request is no longer a traceback in the log.
- `--verbose` adds every request, at debug level. In the journal, warnings
  and errors are filed at their own priority, so `journalctl -u
  openchassis-server -p warning` shows just those.

### `make install` doesn't rebuild an unchanged driver

- **The driver is built only when its package changed**, or for a kernel
  that doesn't have it yet. Every run used to remove the DKMS registration,
  fetch the stock source again and build it for every kernel with headers,
  then reload the module. The package's version is a hash of its contents,
  so the same version already installed for a kernel is the same build.
- **The module is reloaded only when something new was built for the
  running kernel**, or what's loaded isn't DKMS's.
- `make install REBUILD=1` does the full rebuild, which also checks whether
  the kernel's own driver knows the machine yet. `make repair` always does.

### An open app window survives a daemon restart

- **The daemon keeps its token across a restart** (`make install` restarts
  it), as long as the same user is at the keyboard. An open window used to
  be refused every change ("no valid X-OpenChassis-Token") until it was
  closed and opened again. A token file it can't trust (not 0400, not that
  user's, a link, not a token) is replaced, as before, and every boot
  still starts with a new token.
- Fixed: the first version of this stopped the daemon from starting
  (`AttributeError: 'bool' object has no attribute 'is_set'`): it named an
  attribute `_started`, which `threading.Thread` uses itself. Three threads
  also named one `_stop`, which breaks `join()` on Python 3.11. A test now
  rejects any name `Thread` already uses.

### openchassis-display stops retrying where it can't run

- **Under a compositor without Hyprland's colour matrix** (KDE, GNOME),
  `openchassis-display` exits 2, which its unit doesn't restart. It used to exit
  1 and be restarted every 3 seconds for the whole session.
- `make install` says to run `systemctl --user daemon-reload` when the
  unit was already loaded. Without it, the session's systemd kept starting
  the old `openchassis.displayd`, which no longer exists.

### The G2 gets fan boost, GPU power and CPU power

Each was measured on the machine with a reversible write test first
(2026-12-16).

- **Fan boost** sends both fans to full: bit 6 of `0x0751`. It stays on
  until it's turned off, and a mode change clears it. The app sets it again
  after one.
- **GPU power** caps the RTX 5090 at 95 W plus an offset of 0–55 W, through
  `0x0743`–`0x0746` with the latch at `0x0727` bit 6. The firmware's own
  limit is 175 W, which includes Dynamic Boost. So taking the GPU's power
  can only hold it lower. Handing it back zeroes the registers, latch last,
  which put 175 W back in the test.
- **CPU power** sets the Sustained and Short limits (25–145 W) through the
  AMD SMU, with the ryzen_smu module. In Beast, 100 W held a stress test to
  99.8 W instead of 144.7 W. The limits can't be read back, so they're sent
  again with every apply. Handing them back selects the mode again, which
  puts the firmware's limits back.
- **Fan curves stay off on the G2.** In the write test the CPU fan followed
  its table, but the GPU fan's duty went to 0 and the fan stopped. The test
  put the firmware's control back on its own.
- **Fan boost is now written straight after the mode**, before the power
  limits and fan curves. On the G2 it shares the mode's register, so
  writing it may make the firmware put its own limits back. Whatever
  follows a boost change, or a hand-back, is written again.
- The app keeps Short from going below Sustained.

### Power and fan controls, each with a switch back to the system's

- **The engine has four new capabilities:** fan boost, fan curves, CPU power
  limits and GPU power (cTGP offset). No machine has them yet. Each one is
  turned on for the G2 only after its write test passes.
- **CPU power, GPU power and the fan curves each have a "use the system
  setting" switch, on by default.**
  - While a switch is on, OpenChassis writes nothing for that group and
    reports no drift for it, so other software can set it.
  - Turning a switch back on hands the group back to the firmware once.
- **Your limits and curves sit on top of the mode.** They're written again
  after every mode change, by the app or the profile button, because the
  firmware resets what a mode sets. Fan boost is set after the mode too,
  ahead of them.
- **The app draws these controls from the machine's capabilities.** The G1's
  custom-profile switch, PL sliders and TCC card are hidden on a machine
  without them. The fans page offers System or Custom.
- `vendors/generic/ryzen_smu.py` sends commands to the AMD SMU through the
  ryzen_smu module, for the CPU limits.

### The installer turns the dock on

- **`make install` enables and starts `openchassis-lpp`** on a machine whose
  family has a dock in `config/`, when bleak is importable by root. It used
  to be installed but left disabled, behind a warning, so the app's Cooling
  dock section never appeared. With no dock in range it rescans once a
  minute.
- The sidecar exits cleanly (0) on a machine with no dock in `config/`,
  so systemd doesn't restart it every ten seconds.

### Hardware constants leave the engine

- **Devices come from `config/`.** The keyboard's USB ids, key matrix and
  white-balance table, the light bar's USB id, the panel-profile server and
  the LPP dock's Bluetooth name, UUIDs and pump codes are config data,
  validated by the schemas, and reach the engine as records through
  `machine.peripherals()`.
- **Protocols move to `vendors/`.** The ITE 8233 light bar is
  `vendors/components/ite8233.py` (a `LightbarAdapter`); the LPP's frames are
  `vendors/brands/eluktronics/lpp.py` (a `DockAdapter`). The engine keeps the
  ITE 8291 keyboard driver (`engine/lighting/keyboard.py`, was `ite.py`) and
  the dock's Bluetooth link.
- **Lighting and the dock need the machine in `config/`.** On a machine
  `config/` doesn't know, keyboard lighting, the chin bar and the dock report
  that they are not configured instead of probing for the G1's ids.
- **The battery and charger are found by type**, not as `BAT0`/`AC0`, and a
  wireless mouse's battery is no longer a candidate.
- **The doctor checks the modules the chassis declares** (`driver.requires`)
  rather than acpi_call by name.
- The boundary test now also rejects USB ids, UUIDs and hex numbers wider
  than a byte in the engine's code.

### The G1's code leaves the engine (migration step 5)

- **The engine knows no vendor.** What it used to read off the Uniwill driver
  by path (platform attributes, hwmon, the module name, the hotkey device,
  the host-control check) now comes from the machine's driver adapter.
  `engine/` imports only `vendors.loader`, `vendors.protocols`,
  `vendors.models` and `vendors.compat`, and a test keeps vendor names and
  EC register numbers out of its code.
- **Fixed: the battery card's "Cycles" row.** It showed the G1's cycle
  register decoded on whatever machine it ran on. It is blank until a
  machine's class offers a real count.
- **Gone from the engine:** the G1's mode sequence, power limits, TCC
  offset, fan-table register code, the reactive-keyboard EC bit, and
  `engine/core/ec.py`, `engine/cpu/` and `engine/fans/`. The register code
  is kept, frozen and read-only, in `tools/diagnostics/hydroc16_g1/g1/` for
  the research scripts; the fan-table validator is in
  `vendors/chassis/uniwill/fancurve.py`.
- **Presets** come from a variant's `defaults.presets` and are offered only
  on a machine whose class sets power limits (none yet).
- **Toggles the driver refuses together** (boot on AC and USB power share)
  are refused by the adapter before anything is written.
- **The doctor** asks the machine's driver for its checks and its module
  name; on an unidentified machine it asks the driver `config/` names by DMI.
- Saved profiles no longer get PL1/PL2/PL4, TCC, cTGP or toggle defaults:
  a setting is stored once you set it.

### Docs: vendor-agnostic, with the hardware notes beside their code

The engine's docs and comments no longer assume one maker or one chassis.
What is known about specific hardware moved next to the code that drives it:

- **`vendors/chassis/uniwill/README.md`**: the kernel driver, how the EC is
  reached, the corrections table (`0x0741`, the charge registers, 6 ms
  pacing), what the EC forgets, its traps and `tools/compat_probe.py`. These
  were DESIGN.md §2, §3.8 and §4–4.2, and HANDOFF's first three "things".
- **`vendors/brands/eluktronics/README.md`**: each machine, what works on it,
  GPU mode, CPU power limits and its traps, from the README.
- README, DESIGN and HANDOFF describe the engine and point to those for
  specifics. HANDOFF's layout matches the new package tree. References to the
  moved sections now point to the chassis README.

### engine/ by feature; the interfaces move to ui/

`engine/` is now one subpackage per thing you control: `performance`,
`cpu`, `gpu`, `fans`, `battery`, `lighting`, `keyboard`, `display`, `lpp`,
plus `core`, `security` and `support`. Each keeps its own `models.py`.

- **Run `sudo make install` once after updating.** Module paths changed
  (`engine.lpp.daemon`, `engine.display.daemon`, `python -m ui.app`), and the
  installed units and launcher name the old ones.
- **The interfaces live in `ui/`.** The page the daemon serves is
  `ui/web/index.html`; the desktop app is `ui/app/`; the DankMaterialShell
  plugin and the matugen palette, both at the top of the repo before, are
  `ui/app/plugins/`.
- **The installer adds the shell plugins.** For the user who ran `sudo`: it
  links the DMS plugin into `~/.config/DankMaterialShell/plugins` and
  registers the matugen template, each only if that shell's config is there.
  A link or template left pointing at an older checkout is repointed.
- **The units moved to `install/systemd/`**, which the installer renders from.

### The engine drives the machine's class

The daemon no longer has its own idea of which machine it is on.
`engine/model.py` is gone; `engine/machine.py` asks `vendors/` once and
keeps the machine's class, and everything that wrote hardware asks that
class for a capability instead of a model for a feature.

- **The G1 is refused.** Its data stays in `config/` without a
  `base_firmware`, so the daemon reads it and writes nothing. Its power
  limits, fan curves, TCC offset, presets and fan boost aren't any
  machine's capability yet, so a saved profile's values for them are
  dropped quietly rather than failing on every reconcile.
- **One copy of the G2's facts.** The mode values, the GPU-mode variables,
  labels and notes now come only from `config/`; the copies in
  `nativemode.py` and `gpumode.py` are gone. `gpumode.py` keeps what's the
  operating system's: the pre-flight checks, which GPU drives the panel,
  and the confirm and risk gates.
- **The engine's EC writes nothing.** Every write goes through the
  machine's class, by register name, and only to registers its data marks
  `rw`.
- **The installer and the doctor ask `config/`.** By DMI, since the chassis
  can't be read before acpi_call is set up; the daemon still confirms it
  from the EC before writing. A missing PyYAML or jsonschema is named as
  such instead of reading as "wrong laptop". `OPENCHASSIS_ASSUME_SUPPORTED=1`
  still gets past blank DMI after a firmware flash, and still chooses
  nothing: an unidentified machine is read-only.
- `/api/status` carries `machine`: the name, why, each capability and where
  it comes from (`config` or `driver`), and the firmware status.

### HYDROC-16 G2: its own performance modes

The G2's three modes now switch from OpenChassis, and the Performance button
cycles them as it does under Windows. Measured on a G2 before anything was
unlocked, with local probes that only read the EC, then reversible
single-register writes, then a load test in each mode:

- **One write is the whole switch.** The firmware's own button cycle changes
  `0x0751` and fills in five registers itself. A single write of `0x30`,
  `0x20` or `0xA0` with the driver loaded does exactly what a press does,
  LED included. Nothing of the G1 sequence (fan tables, latch, power limits)
  or of UCU's longer one is written.
- **They are real limits.** Under the same all-core load: Beast (purple)
  145 W sustained, Balanced (blue) 85 W, Office (green) 45 W.
- **Checked, not assumed.** After the write, the firmware's own mode record
  (`0x07E8`) must follow within 2 s, or the change is reported as failed.
- `0x0751` is the only EC register writable on the G2. **Fan boost** (bit 6
  of it) is now its own feature and stays off there, unmeasured; the desktop
  app hides its switch. Presets, power limits and fan curves stay read-only,
  and the banner now says exactly that.
- `engine/nativemode.py` keeps a layout per model, as `gpumode.py` does: what
  each mode writes, which values read as which mode (only those the firmware
  was seen to use), and the button order, which on the G2 is the firmware's:
  Beast, Balanced, Office.
- With presets unwritable, the button cycles modes on the G2 even where the
  profile says `button_cycle: presets`.

### The installer is Python: `make install`, `make check`, `make repair`

`install.sh` is gone. The Makefile at the root hands off to the `install/`
package:

- **`install.py`** does what is the same everywhere: identify the machine,
  build the module with DKMS, load it at boot, install the units and the app.
  It identifies the machine with the daemon's own code, so the
  installer and the daemon can no longer disagree.
- **One module per distribution** (`arch.py`, `fedora.py`, `opensuse.py`),
  each implementing `platform.py` and chosen from `/etc/os-release`, says what
  things are called there and how to get `acpi_call`. Anything unrecognised
  gets generic names. openSUSE's names are untested, and the installer says so.
  `make install DISTRO=...` overrides the detection.
- **`make repair`** (`repair.py`) fixes what doctor reports broken, and
  nothing else: it rebuilds the module, loads `acpi_call`, or reloads a driver
  whose EC stopped listening. The daemon's Repair button and the desktop
  window's pkexec repair now run this same code. They used to run
  `install.sh --module`, which could only rebuild.
- Refused before anything changes: image-based systems (ostree), where DKMS
  cannot write the module tree, and systems without systemd. A warning when
  Secure Boot is on, with the command that enrols DKMS's signing key.
- doctor's `acpi_call` advice comes from the same platform modules.

### HYDROC-16 G2, read-only

OpenChassis now knows there are two HYDROC-16s. The G2 (AMD Ryzen 9 9955HX3D,
RTX 5090) shares the G1's name, its ITE EC and its ACPI accessors, but not its
register map, so it is accepted but not yet controlled:

- **Which machine is told apart.** `engine/model.py` identifies the
  generation from DMI (the G2 stamps "Eluktronics Inc." and puts "G2" in
  product name and SKU) and from the EC's own PROJECT_ID at `0x0740` (0x19
  on the G1, 0x1A on the G2). If the two disagree, or the EC reports a
  project this code has never seen, nothing is written.
- **The EC is read-only on a G2.** `EC.write()` itself refuses any register
  a model has not had verified, before acpi_call is touched, so no code path
  can write an unmeasured address. On the G1 nothing changes. Power limits,
  fan curves, performance modes and the custom-profile latch are left out of
  apply and drift on the G2, and the UI says why with a single banner.
- **No CPU temperature limit on the G2.** `0x0786` is the TCC offset on the
  Intel G1, and a fan PWM default on the G2: writing a TCC value there has
  been reported to pin the machine at 20 W. It is neither read as a
  temperature limit nor written.
- **GPU mode switches on the G2.** It lives in `OemMagicVariable[0x62]`
  (0 Hybrid, 1 dGPU, 2 iGPU), and a write only sticks after `OemMagicDoor`
  is set to `0x01`. The vendor's Windows tool also writes the EC's copy at
  `0x072A`; OpenChassis does not need to. Measured: with only the firmware
  byte changed from dGPU to Hybrid, the machine booted in Hybrid and the
  BIOS set `0x072A` to match. Both GPUs stay on the PCI bus in dGPU-only
  mode, so a pending reboot is judged by which GPU drives the internal
  panel. The door is written, never created. Only Hybrid and dGPU-only are
  offered: the G2 BIOS menu has no iGPU-only setting, so it could not undo
  that mode. If iGPU-only was set elsewhere, it is shown, and you can switch
  out of it.
- **Kernel module.** There's a new DMI entry for the G2: fn lock, super key,
  temperatures, fans, battery charge modes and AC auto-boot. Not cTGP: claiming it
  makes the driver overwrite the GPU's power offsets on load, and the G2's
  values there have not been read yet.
- Doctor, the desktop app and `install.sh` accept the G2 and still refuse
  every other chassis, including other Eluktronics models.
- A setting the bound driver does not expose (the G2 has no touchpad toggle
  or USB powershare attribute) is skipped instead of failing every apply.
- `compat_probe.py` checked for the `INOU0000:00` directory, which exists
  whether or not a driver is bound. It now checks the driver symlink, names
  the driver, reports the detected model, and reads the registers the next G2
  decisions depend on.
