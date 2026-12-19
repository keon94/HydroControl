# OpenChassis for DMS

A bar widget and flyout for DMS (the Dux / Dank Material Shell), on Hyprland or
niri. The bar shows the CPU temperature or package power; the flyout carries
what you reach for often:

- **Live** — CPU and GPU temperature, package power with a one-minute trace,
  fan speeds
- **Power mode** — your presets, or the machine's own modes
- **CPU temperature limit** — type the temperature the CPU should throttle at
  and press Set (95 °C is an offset of −5); the header shows what is in force
- **Battery** — charging mode, charge limit, Power Saver
- **Fans** — firmware control or a curve, and which preset curve
- **Graphics** — the current mode; switching opens the full app, because it is
  a firmware write that needs a reboot

Per-key lighting, the lightbar, power-limit sliders, the curve editor, display
modes and the cooling dock stay in the full app (the ↗ button opens it).

## How it works

It is a client of `openchassis-server`, the root daemon on `127.0.0.1:8781`, and
runs as you. It changes nothing itself; every change is a request the daemon
validates exactly as it does for the app.

- Changes carry the token from `/run/openchassis/token`, which the daemon hands to
  the user at the keyboard. Without it the flyout is read-only.
- It asks on no timer: `curl` keeps the daemon's event stream
  (`/api/events`) open, which brings the readings at the interval picked in
  the app's Settings (one EC read shared by every client) and says what
  changed, which is then asked for again. It needs `curl`.

## Install

Needs a openchassis-server with `/api/events` running, and `curl`.

`sudo make install` links this directory into
`~/.config/DankMaterialShell/plugins/openChassis` for the user who ran it, when
that user has a `~/.config/DankMaterialShell`. By hand:

```bash
ln -s /path/to/OpenChassis/desktop/plugins/dms ~/.config/DankMaterialShell/plugins/openChassis
```

Either way, enable it once:

```bash
dms ipc call plugins enable openChassis
```

Then add **OpenChassis** to the bar in Settings → DankBar layout.
