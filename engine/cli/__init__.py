# SPDX-License-Identifier: MIT
"""
engine.cli — the command line: inspect and apply the machine's state, check
the install, the panel's colour profile, the profile and the lock keys.

    python3 -m engine.cli status              what is available
    python3 -m engine.cli state               actual hardware state
    python3 -m engine.cli telemetry           live readings
    python3 -m engine.cli drift               hardware vs saved profile
    sudo python3 -m engine.cli apply          reconcile hardware to profile
    sudo python3 -m engine.cli apply --dry-run
    sudo python3 -m engine.cli doctor         every prerequisite, with fixes
    python3 -m engine.cli --help              the rest

Built on Typer: app.py is the root, a module per concept holds its
commands. Nothing outside this package imports it; what the commands
share with the daemon (the profile, the health checks) lives where the
daemon finds it (engine.core.profile_store, engine.support.health).
"""
