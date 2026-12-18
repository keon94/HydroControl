# SPDX-License-Identifier: MIT
"""
hydroc.server — local HTTP bridge between the UI and the hardware.

The UI is unprivileged HTML; EC access needs root. Rather than give the browser
privileges, this daemon runs as root, binds to loopback only, and exposes a
narrow JSON surface (FastAPI, served by uvicorn):

    GET  /api/status      what is available (driver, hwmon, EC)
    GET  /api/telemetry   live readings, ~1 Hz; ?gpu=1 adds the GPU's (never wakes it)
    GET  /api/state       actual hardware state + drift vs saved profile
    GET  /api/power       CPU and GPU power: limits, and whether they're the system's
    GET  /api/fan         fan curves: limits, named profiles, and the curves in force
    GET  /api/presets     the presets by mode, each mode's active one, and the one applied
    GET  /api/logs/stream the daemon's log as it's written (Server-Sent Events)
    POST /api/preset      put a preset in force; it becomes its mode's active one
    POST /api/presets/{save,rename,delete,activate}    the user's presets; a mode's active one
    POST /api/presets/on-power   {source: "ac"|"usbc"|"battery", id|null}: the preset a change to it applies
    POST /api/fan/profiles/{save,rename,delete}  a cooling's fan profiles; saving the one
                          in force writes it (which is in force is the preset's to say)
    GET  /api/lpp/profiles                    the dock profiles: a fan and a pump curve each
    POST /api/lpp/profiles/{save,rename,delete}  the same, for the dock
    POST /api/apply       reconcile hardware to the settings given; persist saves them

and the rest, a module each in routes/: lighting, battery, the cooling dock,
the lock keys and the colour profile. Every request and reply is a model
in models/ (ui/clients/openapi.json is built from them): a request with a
key its route doesn't take, or a value of the wrong type, is refused.

Every POST needs the X-HydroControl-Token header (hydroc/security/apitoken.py)
and a JSON body said to be one: loopback is shared by every process on the
machine, and only root and the user at the keyboard can read the token. The
checks are in guard.py, ahead of every route.

    daemon.py   the hardware, the saved profile and the services, in one object
    app.py      the FastAPI app for a Daemon: its routes, then the page
    routing.py  what every route runs through: the guard, logging, failures
    main.py     binding the port, the services, uvicorn

    sudo python3 -m hydroc.server            # http://127.0.0.1:8781
    sudo python3 -m hydroc.server --verbose  # and uvicorn's routine lines, at debug

It logs what it is and what it does (hydroc/support/logs.py): the build and
the machine at start, every change a write makes or fails to make, refused
requests and why, and a traceback for anything that breaks. Installed, that
is `journalctl -u hydroc-server`.
"""
