# HydroControl units

The EC forgets the charging profile, the custom-profile latch and the CPU power
limits on every power cycle. `hydroc-server` puts them back.

## One service

`hydroc-server` is the one system unit. It is enabled at boot, runs as root,
and does each of its jobs as a service inside the one process
(`hydroc/core/services.py`):

| service          | what it does                                              |
|------------------|-----------------------------------------------------------|
| `apply`          | the saved settings into the hardware, once a boot and after every resume |
| `tokens`         | hands the desktop app its API token                       |
| `profile-button` | the keyboard's profile key                                |
| `lock-keys`      | Num and Caps Lock as a desktop session starts             |
| `presets`        | presets that follow the cooling and the power source      |
| `power`          | Power Saver and lighting on battery                       |
| `dock`           | the cooling dock's Bluetooth link, where config/ has one  |
| `events`         | the kernel's uevents and logind's wake-ups, for the rest  |

One that fails to start is logged and the rest run.
`curl -s 127.0.0.1:8781/api/services` shows each one.

`hydroc-display` is a user unit, not a system one: it drives Hyprland's colour
matrix, which belongs to the user's session.

## Install

`sudo make install` deploys the checkout to `/opt/hydrocontrol` (root-owned;
`install/deploy.py`) and renders these from there, `@INSTALL_DIR@` becoming
that copy, never the checkout:
`hydroc-server` into `/etc/systemd/system`, enabled and restarted;
`hydroc-display` into `/etc/systemd/user`. It disables and removes the units
of older installs (`hydroc-apply`, `hydroc-resume`, `hydroc-lpp`). Don't copy
the units by hand: unrendered, they point nowhere. A drop-in that sets
`WorkingDirectory` or `PYTHONPATH` elsewhere overrides the unit, and the
installer names it.

## Profile

Settings live in `/var/lib/hydroc/hydroc.db` (SQLite), set from the app.
Until something is saved there the defaults apply. To edit by hand, export
the profile as JSON, edit it, and import it:

    python3 -m hydroc.cli profile export profile.json
    sudo python3 -m hydroc.cli profile import profile.json
    sudo python3 -m hydroc.cli apply

An older install's `/etc/hydroc/profile.json` is taken in on the service's
first start and kept as `profile.json.bak`. `apply` only writes settings that differ from actual hardware state,
and verifies every EC write by reading it back.

## Check

    python3 -m hydroc.cli drift      # exit 1 if hardware disagrees with profile
    systemctl status hydroc-server
    journalctl -u hydroc-server -b   # each service's lines, this boot

## Notes

- `PYTHONPATH` points at the tree the installer ran from.
- `apply` is idempotent; `sudo python3 -m hydroc.cli apply` runs it by hand.
- A restart of the server the same boot doesn't apply again: `/run/hydroc`
  marks that this boot's apply is done.
- The cooling dock's link: `HYDROC_LPP=off` in the server's environment
  (`sudo systemctl edit hydroc-server`) turns it off; `HYDROC_LPP_MAC` gives
  the dock's address.
