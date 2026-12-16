# HydroControl persistence units

The EC forgets the charging profile, the custom-profile latch and the CPU power
limits on every power cycle. These units re-apply them.

## Install

`sudo make install` renders these (`@INSTALL_DIR@` becomes the checkout) into
`/etc/systemd/system`, `hydroc-display` into `/etc/systemd/user`, and enables
`hydroc-apply` and `hydroc-resume`. Don't copy them by hand: unrendered, they
point nowhere.

## Profile

Settings live in `/etc/hydroc/profile.json`. Create it from the defaults:

    sudo python3 -m hydroc.cli write-default-profile

Then edit. `apply` only writes settings that differ from actual hardware state,
and verifies every EC write by reading it back.

## Check

    python3 -m hydroc.cli drift      # exit 1 if hardware disagrees with profile
    systemctl status hydroc-apply

## Notes

- `PYTHONPATH` points at the tree the installer ran from.
- `apply` is idempotent; running it repeatedly is safe.
- The resume unit is insurance. Suspend usually keeps the EC powered, but the
  platform driver restores several registers on resume, which suggests some
  state is lost.
