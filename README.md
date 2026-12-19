# OpenChassis

[![CI](https://github.com/keon94/OpenChassis/actions/workflows/ci.yml/badge.svg)](https://github.com/keon94/OpenChassis/actions/workflows/ci.yml)

Linux control for laptops whose maker ships only a Windows control centre:
performance modes, power limits, fans, GPU mode, battery charging, keyboard
and lightbar RGB, and external peripherals such as a cooling dock. One small
privileged daemon serves a browser page, a desktop window and a tray icon.

OpenChassis is an engine, not a port for one model. **A laptop's firmware is
described, not programmed into the app**: what the machine is lives in
`config/` as data, the few things that need code live in `vendors/`, and
the engine, daemon and UI only ask the machine what it can do. A new
machine is a new description; the application doesn't change.

## How a machine is described

| | What it holds | Written as |
|---|---|---|
| **`config/`** | Every fact about the hardware: how to identify the machine (DMI, CPU and GPU silicon), how to reach its EC, its named registers with their bits and whether each may be written, the firmware versions each was measured on, its modes, its power-limit bounds, its peripherals (USB ids, key matrix, Bluetooth dock) and the labels the UI shows | YAML, checked against JSON Schema in `config/schema/`, at three levels: core, chassis, brand |
| **`vendors/`** | What a description can't say: the order of writes, waiting for the firmware to confirm, protocol frames. One class per machine variant, composing shared parts (a chassis's EC transport, UEFI variables, AMD's SMU, cpufreq) | Python, implementing the capability interfaces in `vendors/protocols.py` |
| **`engine/`** | The daemon, its services, the API and the page. It knows no machine, register or driver: it asks for a capability (`machine.supports("modes")`) and calls it | Python, TypeScript |
| **`patches/`** | Additions to the stock kernel driver for machines it doesn't know yet, built by DKMS for each kernel | C (GPL-2.0) |

A register and a mode, as data (`config/brands/<brand>/<family>.yaml`):

```yaml
registers:
  mode:
    addr: 0x0751
    access: rw                 # never written unless measured, and marked so
    description: The performance mode. One write does what a press of the button does.
    fields:
      fan_boost: { bit: 6, description: Both fans to full until cleared. }
modes:
  office:
    value: 0xA0
    label: Office              # what the UI shows
    description: The machine's own quiet mode. 45 W sustained and short.
    cpu_power: { sustained: 45, short: 45 }
```

The variant's class asks for registers by name, and checks the firmware
took the write (`vendors/brands/<brand>/<family>/<model>.py`):

```python
@variant("<brand>/<family>/<model>-<cpu>-<gpu>")
class Model(MachineProtocol):
    CAPABILITIES = frozenset({"modes", "fan_boost", "cpu_power", "fan_curve"})
    FOLLOW_S = 2.0

    def apply_mode(self, mode: str) -> None:
        value = self.data.data["modes"][mode]["value"]
        self.ec.write("mode", value)
        mask = self.ec.mask("mode_record", "beast", "office")
        if self.ec.wait_for("mode_record", mask, value & mask, self.FOLLOW_S) is not None:
            raise MachineError("the firmware did not take it")
```

At start, `vendors.loader.detect()` validates every file, matches the
machine to exactly one variant, picks the data measured on its EC and BIOS
versions, and builds its class. Anything short of one clean match leaves
the machine unidentified, and nothing is written.

**Adding a machine:** measure it, add a variant to its family's YAML, add
its class composing its chassis's parts, and a `patches/` entry if the stock
driver doesn't know it. The full design is
[docs/declarative-vendors.md](docs/declarative-vendors.md); the rules for
editing machine data are in [config/brands/README.md](config/brands/README.md).

## Machines

| Machine | Status | Details |
|---|---|---|
| **Eluktronics HYDROC-16 G2** | Developed on. Each control is unlocked once it has been measured on this machine. | [vendors/brands/eluktronics](vendors/brands/eluktronics/README.md) |
| **Eluktronics HYDROC-16 G1** | Supported, **untested**: measured on one, but the code that writes it was rewritten since. The app says so. | [vendors/brands/eluktronics](vendors/brands/eluktronics/README.md) |

Both are on the Uniwill chassis ([vendors/chassis/uniwill](vendors/chassis/uniwill/README.md)),
whose `tools/compat_probe.py` says whether another Uniwill laptop is close
enough to try. The app shows only what your machine supports, and says why
a control is missing.

> **Beta.** This writes to your laptop's embedded controller. Read
> [Safety](docs/guide.md#safety) first. The installer refuses a machine
> that isn't in `config/`.

## Install

```bash
make check      # what's missing, in your distribution's terms; changes nothing
make install    # deploy to /opt/openchassis and install (asks for sudo)
openchassis     # or OpenChassis in the application menu
```

`make install` sets up the kernel driver through DKMS where the machine
needs one, and one systemd service, `openchassis-server`, that re-applies
your settings after every power cycle and resume (the EC forgets them) and
serves the page on `127.0.0.1:8781`. Requirements per distribution, the
API token, GPU mode, colour profiles and troubleshooting (`make doctor`,
`make repair`) are in [docs/guide.md](docs/guide.md).

## Documentation

| | |
|---|---|
| [docs/guide.md](docs/guide.md) | Installing, using and troubleshooting it; safety; reporting a problem |
| [docs/declarative-vendors.md](docs/declarative-vendors.md) | `config/` and `vendors/`: the schemas, the classes, identification, the write guard, the kernel driver, adding a machine |
| [docs/architecture-backend.md](docs/architecture-backend.md) | Diagrams: the layers, identifying the machine, a change end to end, the services |
| [docs/architecture-ui.md](docs/architecture-ui.md) | Diagrams: who shows the page, inside the page, the event stream, editing |
| [docs/DESIGN.md](docs/DESIGN.md) | The design: why a daemon, the services, the API, storage, privileges |
| [docs/ui.md](docs/ui.md), [web/README.md](web/README.md) | The UI's principles; the page's code |
| [docs/HANDOFF.md](docs/HANDOFF.md) | Orientation for whoever works on it next |
| [docs/CHANGELOG.md](docs/CHANGELOG.md) | What changed since the fork |

## Where it comes from

OpenChassis began as a fork of
[HydroControl](https://github.com/Gumwars/HydroControl), by Avram Stanton and
Gumwars: a Linux replacement for the Eluktronics Control Center, written for
one machine, the HYDROC-16 G1. Its EC findings, the lightbar and dock
protocols, and its safety rules are the ground this project stands on. The
fork was taken at HydroControl's commit `4a75553` (2026-12-03).

HydroControl is the control centre for the HYDROC-16 G1. OpenChassis takes
that work and makes the machine a description: the HYDROC-16 G1 and G2 are
its first two, kept in `config/` and `vendors/` like any other, and the rest
of the tree names no machine. HydroControl's releases (0.9.0 to 0.9.11) are
its own; [the changelog](docs/CHANGELOG.md) starts at the fork.

## Licence

**MIT** ([LICENSE](LICENSE)): Copyright (c) 2026 Keon Amini, and (c) 2026 the
HydroControl contributors for the work it was forked from.

**`patches/` is GPL-2.0-or-later**, since it's compiled into the kernel's
GPL drivers; nothing may be copied out of it into the MIT tree. `acpi_call`
and `ite8291r3-ctl` (GPL-2.0) are installed separately, not redistributed.
Protocol facts learned from other projects are credited where they're used
and in [DESIGN.md](docs/DESIGN.md#credits); register addresses and packet
layouts are facts about the hardware and carry no licence.
