# SPDX-License-Identifier: MIT
"""
hydroc.cli — the command line: inspect and apply the machine's state, check
the install, the panel's colour profile, the profile and the lock keys.

    python3 -m hydroc.cli status              what is available
    python3 -m hydroc.cli state               actual hardware state
    python3 -m hydroc.cli telemetry           live readings
    python3 -m hydroc.cli drift               hardware vs saved profile
    sudo python3 -m hydroc.cli apply          reconcile hardware to profile
    sudo python3 -m hydroc.cli apply --dry-run
    sudo python3 -m hydroc.cli doctor         every prerequisite, with fixes
    python3 -m hydroc.cli --help              the rest

Built on Typer: app.py is the root, a module per concept holds its
commands. Nothing outside this package imports it; what the commands
share with the daemon (the profile, the health checks) lives where the
daemon finds it (hydroc.core.profile_store, hydroc.support.health).
"""
