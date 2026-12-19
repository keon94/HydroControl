# Declarative vendors

How OpenChassis describes a machine: data in `config/`, one class per
variant in `vendors/`, and an engine that knows neither. The engine
identifies the machine through `loader.detect()`, drives it through its
class and the chassis driver's adapter, and imports nothing from `vendors/`
but the loader, the protocols and the records. What's still open is under
[Still open](#still-open).

The examples are the repository's own files, cut down: the chassis file
`config/chassis/uniwill.yaml`, the brand file
`config/brands/eluktronics/hydroc-16.yaml`, and one of its variant
classes. What
is known about those machines is in
[`vendors/chassis/uniwill/README.md`](../vendors/chassis/uniwill/README.md)
and [`vendors/brands/eluktronics/README.md`](../vendors/brands/eluktronics/README.md).

## Why

If the engine knows machines, adding one means editing its identity and
write allow-list, its mode sequence, its GPU-mode layout, the feature
gating, the profile button's cycle and the UI, and the EC code ends up
mixing access to the EC with one model's register meanings.

This design has four goals:

1. The engine talks to one interface, whatever machine it runs on, and knows
   nothing about chassis, brands, models or registers.
2. Everything specific to one model lives in one class.
3. Facts about the hardware (addresses, values, firmware versions, defaults,
   UI text) live in YAML, checked by JSON Schema.
4. Nothing in the format assumes one brand or one chassis design: another
   chassis or brand adds its own schema and package without changing the
   core.

## Three levels

| Level | What it is | Schema | Python | Data |
|---|---|---|---|---|
| **Core** | What every machine has: identity, DMI match, firmware, patches, named registers, modes, descriptions | `config/schema/core.yaml` | `vendors/loader.py`, `vendors/protocols.py` | the core fields of every file |
| **Chassis** | Who designed the hardware and wrote the EC firmware (for example Uniwill). How to reach the EC and identify the model; the shape of chassis features such as fan tables and GPU-mode variables | `config/schema/chassis/<name>.yaml` | `vendors/chassis/<name>/` | `config/chassis/<name>.yaml`, and chassis sections in brand files |
| **Brand** | Who sells and configures it (for example Eluktronics). The models, their measured data, and anything only that brand has (for example a cooling dock) | `config/schema/brands/<name>.yaml` | `vendors/brands/<name>/` | `config/brands/<name>/<family>.yaml` |

Each level's Python reads its own level's data. The loader handles the
core; `vendors/chassis/<chassis>/` interprets the chassis's sections;
`vendors/brands/<brand>/` interprets the brand's. The engine sees none of
it.

## Who does what

| Part | Holds | Does not hold |
|---|---|---|
| `config/` | Static data: identification, firmware versions, register addresses and access, mode values, defaults, UI text | Anything Python: no module paths, no class names, no steps |
| A variant class in `vendors/brands/` | All runtime logic for one model: the order of steps, waits, read-backs, safety checks, quirks | Addresses or values. It asks for registers by name |
| `vendors/chassis/`, `vendors/generic/` | Transports and procedures shared by more than one model, used by the variant classes (composition, not inheritance) | Anything about one model |
| `patches/` | The kernel driver's additions, as C the driver compiles: one hook per chassis, one machine entry per variant. GPL-2.0-or-later | Anything OpenChassis's Python reads at runtime, except the flags the loader checks |
| The engine in `engine/` | When to act (UI, boot restore, resume, Performance button), saving settings, reporting, operating-system checks, generic concepts such as presets and the fan-curve editor | Any knowledge of registers, chassis, brands or models. It imports only `vendors.protocols`, `vendors.loader` and `vendors.models` |

**The config is the source; the kernel driver is the fallback, not the
other way round.** A capability the variant's class implements from its
YAML registers is used even where the driver offers the same feature. The
driver supplies only what the class leaves out, through sysfs, and a
register the driver owns can't be marked `rw` in the YAML. See "The kernel
driver" for the order and the ownership rule.

## Layout

With one chassis (`uniwill`) and one brand (`eluktronics`):

```
vendors/
  protocols.py              the capability interfaces the engine codes against,
                            MachineProtocol, @variant, Unsupported
  models.py                 the records: VariantData, Mode, Toggle, Reading, ...,
                            and what the loader reads (Variant, Firmware, ...)
  loader.py                 detect(): load and validate the YAML, identify,
                            merge patches, build the variant's object
  compat.py                 what Python 3.10 lacks (typing.override)
  generic/                  standards, not a vendor
    uefi.py                 UEFI variables
    ryzen_smu.py            the AMD SMU's mailboxes (ryzen_smu)
    cpufreq.py, tcc.py      what the kernel offers on any machine
    models.py
  components/               parts many makers fit: a protocol per controller,
                            built from config/'s `peripherals:`
    ite8233.py              the ITE 8233 light bar (hidraw feature reports)
    models.py
  chassis/
    uniwill/
      ec.py                 EC transport: acpi_call, ECRR/ECRW, the 6 ms gap,
                            the lock, the write guard, and the raw route for probes
      driver.py             the kernel driver: machine-file checks, the adapter
      cpupower.py, templimit.py, fanswitch.py, fancurve.py, fantables.py,
      gpumode.py            each capability's routes on this chassis
      models.py
  brands/
    eluktronics/
      hydroc16/             one family
        g1.py, g2.py        @variant("eluktronics/hydroc-16/g2-amd-ryzen_9955hx3d-nvidia-rtx_5090"), ...;
                            compose chassis.uniwill and generic/
      lpp.py                the cooling dock's frames (a DockAdapter), from the
                            family's `dock:`

config/
  schema/
    core.yaml
    chassis/
      uniwill.yaml
    brands/
      eluktronics.yaml
  chassis/
    uniwill.yaml            facts shared by every machine on the chassis
  brands/
    README.md               what these files control, and the warning
    eluktronics/
      hydroc-16.yaml        one family: its variants and their data

patches/                    GPL-2.0-or-later: compiled into the kernel driver
  chassis/
    uniwill/
      hook.patch            two #include points in the stock uniwill-acpi.c
      machines.h            what UNIWILL_MACHINE(...) expands to at each
  brands/
    eluktronics/
      hydroc-16-g2-amd-ryzen_9955hx3d-nvidia-rtx_5090.h, ...
                            one UNIWILL_MACHINE(...) each: DMI match and flags
```

Packages may use each other: a brand's class composes a chassis transport
and generic helpers. The variant key is `<brand>/<family>/<variant>`,
built from the YAML, where `<variant>` is the entry's model, its makers,
and the first of its CPU and GPU models (the ones its data was measured
on), joined by `-`:
`<model>-<cpu_vendor>-<cpu_models[0]>-<gpu_vendor>-<gpu_models[0]>`.
One model can ship with an Intel or an AMD CPU, or another GPU, and DMI
may not tell them apart, so the loader also matches the CPU's name in
/proc/cpuinfo and the GPU's in the PCI ID list (`vendors/silicon.py`).
CPU and GPU models that share all of an entry's data are listed in it;
a build whose data differs is an entry of its own. No machine may fit
two entries. The loader connects each variant to the class registered
under the same key. A family subpackage (`hydroc16/` above) keeps two
families' variants of the same name from colliding.

Records (dataclasses) live in a `models.py` beside the code that uses them,
and a table of records beats a table of tuples: `SENSORS` is `Sensor`s, not
`(id, stem, unit, scale)`. A method that replaces its base's says so with
`@override` (from `vendors.compat` until the floor is Python 3.12).

## The YAML

### A chassis file: `config/chassis/uniwill.yaml`

```yaml
name: Uniwill
description: >
  Uniwill (Tongfang) laptop designs, sold under several brands. How to reach
  the EC and identify the machine, nothing about what its registers mean:
  that differs between models (0x0751 bit 7 stopped the G1's fans; on the
  G2 it is the Office bit), so registers live in each brand's file.

ec:
  acpi_call: /proc/acpi/call          # needs the acpi_call kernel module
  read_method: '\_SB.INOU.ECRR'
  write_method: '\_SB.INOU.ECRW'
  platform_device: INOU0000:00
  access_gap_ms: 6                    # uniwill-acpi.c's UNIWILL_EC_DELAY_US; faster stopped the G1's fans

identity:
  project_id: 0x0740                  # read-only, one byte per model
```

The chassis file has no registers. What a register means isn't a chassis
fact: two models on one chassis can give the same bit different meanings
(the description above has one), so there are no rules for merging chassis
registers into model registers.

### A brand file: `config/brands/eluktronics/hydroc-16.yaml`

One family, two variants. The first shows every kind of section; the second
only what differs.

```yaml
brand: Eluktronics
family: HYDROC-16
chassis: uniwill                      # config/chassis/uniwill.yaml

variants:                             # a list: one entry per build

  - model: g1
    cpu_vendor: intel
    cpu_models: [i9_14900hx]          # words of the CPU's name, joined by _
    gpu_vendor: nvidia
    gpu_models: [rtx_4090]            # words of the GPU's PCI name
    name: HYDROC-16 G1
    match:
      dmi:
        sys_vendor: [ELUKTRONICS]
        product_sku: [HYDROC-16 G1]
      chassis: { project_id: 0x19 }

    untested: This project has no G1 left to run it on.

    ec:
      versions: ["1.17"]
      registers:
        mode:            { addr: 0x0751, access: rw, fields: { boost: { bit: 6 }, fan_user: { bit: 7 } } }  # bit 7 stopped the fans with empty tables
        custom_latch:    { addr: 0x0727, access: rw, fields: { armed: { bit: 6 }, double_pl4: { bit: 7 } } }
        ap_oem:          { addr: 0x0741, access: ro, fields: { manual_control: { bit: 0 }, rgb_reactive: { bit: 3 } } }  # uniwill-laptop writes it
        charge:          { addr: 0x07A6, access: ro, fields: { profile: { bit: 4, width: 2 } } }
        pl1:             { addr: 0x0783, access: rw }
        pl2:             { addr: 0x0784, access: rw }
        pl4:             { addr: 0x0785, access: rw }   # half scale when custom_latch.double_pl4
        tcc_offset:      { addr: 0x0786, access: rw, fields: { offset: { bit: 0, width: 7 }, enable: { bit: 7 } } }
        fan_universal:   { addr: 0x07C5, access: rw, fields: { split: { bit: 7 } } }
        fan_enable:      { addr: 0x07C6, access: rw, fields: { custom: { bit: 2 } } }
        fan_cpu_up:      { addr: 0x0F00, length: 16, access: rw }
        fan_cpu_down:    { addr: 0x0F10, length: 16, access: rw }
        fan_cpu_duty:    { addr: 0x0F20, length: 16, access: rw }
        fan_gpu_up:      { addr: 0x0F30, length: 16, access: rw }
        fan_gpu_down:    { addr: 0x0F40, length: 16, access: rw }
        fan_gpu_duty:    { addr: 0x0F50, length: 16, access: rw }
        fan_caps:        { addr: 0x078E, access: ro, fields: { charge_profile: { bit: 3 }, fan_control: { bit: 6 } } }
        limits_balanced: { addr: 0x0730, length: 3, access: ro }   # the EC's own PL1/PL2/PL4 per mode
        limits_office:   { addr: 0x0734, length: 3, access: ro }
        limits_beast:    { addr: 0x07A7, length: 3, access: ro }
        tcc_defaults:    { addr: 0x07D8, length: 3, access: ro }   # balanced, office, beast
        pl1_live:        { addr: 0x046A, access: ro }
        pl2_live:        { addr: 0x046B, access: ro }
        pl4_live:        { addr: 0x046F, access: ro }
        charge_cycles:   { addr: 0x04A6, width: 2, endian: little, access: ro }

      modes:
        beast:    { value: 0x10, description: "Turbo: the EC's own 205 / 205 / 200 W." }
        balanced: { value: 0x00, description: "Gaming: the EC's own 75 / 75 / 125 W." }
        office:   { value: 0xA0, description: "The EC's own 45 / 45 / 125 W. Sets bit 7: fan tables must be loaded first." }
      mode_cycle: [office, balanced, beast]

      # Capability blocks (core.yaml $defs): what the page shows, then
      # `via:` and that route's own part, naming registers by name.
      cpu_power:
        via: ec                         # the G2's is `via: smu`, with SMU commands
        limits:
          sustained: { label: PL1 · sustained, min_w: 15, max_w: 125, description: "..." }
          short:     { label: PL2 · boost,     min_w: 15, max_w: 125, description: "..." }
          peak:      { label: PL4 · peak,      min_w: 15, max_w: 250, description: "..." }
        ec:
          latch: { register: custom_latch, field: armed }
          registers:
            sustained: { register: pl1 }
            short:     { register: pl2 }
            peak:      { register: pl4, half_scale: { register: custom_latch, field: double_pl4 } }
      gpu_power: { via: driver, min_w: 0, max_w: 25 }      # uniwill-laptop's ctgp_offset
      cpu_temp_limit:
        via: ec
        label: Throttle offset
        description: The CPU slows itself this many °C below its maximum (TjMax).
        min_c: 1
        max_c: 63
        ec: { register: tcc_offset, offset: offset, enable: enable }

      # Uniwill sections, shaped by config/schema/chassis/uniwill.yaml:
      fan_curve:
        fans: [cpu, gpu]
        switch: plain                   # the G2's is edge, with a latch
        duty_full: 200
        settle_ms: 50
        min_points: 3
        max_points: 15
        min_duty: 25
        max_temp_c: 105
        mode_tables:                    # Control Center's, read off a G1: [up °C, down °C, duty %], 0xFF unused
          office:
            cpu: [[55, 0, 0], [57, 48, 30], [59, 58, 30], [61, 60, 30],
                  [63, 62, 30], [65, 64, 35], [67, 66, 35], [69, 68, 45],
                  [255, 70, 55], [255, 255, 55], [255, 255, 55], [255, 255, 55],
                  [255, 255, 55], [255, 255, 55], [255, 255, 55], [255, 255, 55]]
            # gpu, and balanced / beast, as in nativemode.CURVES

    bios:
      # Which BIOS is uncertain: tools/diagnostics/hydroc16_g1 has notes
      # from both, so the range holds both.
      versions: [N.1.09ELUK, N.1.11ELU08]
      gpu_mode:
        variables:
          - { name: UniWillVariable, guid: 9f33f85c-13ca-4fd1-9c4a-96217722c593, offset: 0x62, size: 180 }
          - { name: TpvSetup,        guid: 1c3483d5-1e7e-4450-9806-dede002c974b, offset: 0x01, size: 11 }
        modes:
          igpu:    { value: 0x01, label: iGPU only, igpu_on_bus: true,  dgpu_on_bus: false }
          dgpu:    { value: 0x02, label: dGPU only, igpu_on_bus: false, dgpu_on_bus: true }
          dynamic: { value: 0x04, label: Dynamic,   igpu_on_bus: true,  dgpu_on_bus: true }

  - model: g2
    cpu_vendor: amd
    cpu_models: [ryzen_9955hx3d]      # the measured one first; others only
                                      # once measured the same: they get
                                      # this data written to them
    gpu_vendor: nvidia
    gpu_models: [rtx_5090]
    name: HYDROC-16 G2
    match:
      dmi:
        sys_vendor: [Eluktronics Inc.]
        product_name: [HYDROC-16 G2]
      chassis: { project_id: 0x1A }
    ec:                               # what the EC firmware owns
      versions: ["1.50"]

      registers:
        mode:        { addr: 0x0751, access: rw }
        mode_record: { addr: 0x07E8, access: ro, fields: { beast: { bit: 4 }, office: { bit: 7 } } }  # the firmware updates it after a mode change
        ap_oem:      { addr: 0x0741, access: ro, fields: { manual_control: { bit: 0 } } }             # uniwill-laptop sets bit 0 on load

      modes:
        beast:    { value: 0x30, reads: [0x10], icon: "🚀", description: "The machine's own top mode: 145 W sustained, purple LED.", cpu_power: { sustained: 145, short: 160 } }
        balanced: { value: 0x20, reads: [0x00], icon: "⚖️", description: "85 W sustained, blue LED." }
        office:   { value: 0xA0,                icon: "🍃", description: "45 W sustained, green LED." }
      mode_cycle: [beast, balanced, office]   # icon: optional, shown before the name ("🚀 Beast")

      # fan_curve (switch: edge) and gpu_power (via: ec) as in config/

    bios:                             # what the BIOS owns: UEFI variables, the SMU
      versions: [N.1.39ELU10]
      gpu_mode:
        variables:
          - { name: OemMagicVariable, guid: 9f33f85c-13ca-4fd1-9c4a-96217722c593, offset: 0x62, size: 180 }
        unlock: { name: OemMagicDoor, guid: 9f33f85c-13ca-4fd1-9c4a-96217722c593 }   # written 0x01 just before
        igpu_vendor: amd
        modes:
          dynamic: { value: 0x00, label: Hybrid,    panel: amd }
          dgpu:    { value: 0x01, label: dGPU only, panel: nvidia }
          igpu:    { value: 0x02, label: iGPU only, panel: amd, writable: false }   # no BIOS setting to switch back

    # patches:                        # none yet: each section measured on one version
    #   ec:
    #     - versions: ["1.52", -1]    # 1.52 and later
    #       registers:
    #         mode_record: { addr: 0x07E9 }

```

Notes on the example:

- The long GPU-mode notes and recovery text sit next to `label`; they're
  left out here to keep it readable.
- A register is named only once its meaning is known. One seen to change
  along with the mode, but not understood, isn't listed, and nothing writes
  it.
- The second variant's class derives its confirmation mask from
  `mode_record`'s named fields, and waits for it (see [The
  classes](#the-classes)). The YAML has addresses and values, the class has
  timing.

## The schemas

### Three files per brand file

The loader validates each brand file against core + its chassis's schema +
its brand's schema, combined:

```python
combined = {"allOf": [core, chassis, brand], "unevaluatedProperties": False}
```

It does the same for each variant, with the three levels' `$defs/variant`
(core's `variants` only says each is a map). Each schema's root is its
level's part outside the variants.

`unevaluatedProperties` only sees fields named at the same depth, so an
object two levels fill needs one owner. Core owns `match` and declares a
`chassis` slot in it, which the chassis schema shapes; the chassis owns
`defaults` and `gpu_mode` whole.

**`unevaluatedProperties`, not `additionalProperties`.** Combined with
`allOf`, `additionalProperties: false` makes each part reject the other
parts' fields, so even a valid file fails. `unevaluatedProperties: false`
(JSON Schema 2020-12) is checked once on the combined schema. Tested with
`jsonschema` 4.26, three levels and a nested variant:

| Case | Result |
|---|---|
| Valid file with core, chassis and brand fields | passes |
| Typo at the top level (`lpq`) | rejected |
| Typo inside a variant (`fan_curvez`) | rejected |
| Wrong chassis shape (a fan-curve point of 2 values) | rejected |
| Wrong brand shape (`ble_name: 5`) | rejected |
| Missing core field (variant without `name`) | rejected |

When a nested part fails, the combined schema also reports that part's
fields as unevaluated, which is noise, and `best_match` ranks that noise
first. The loader drops unevaluated-properties errors when there are others
and reports `best_match` of the rest; alone, such an error is a field no
level defines.

### What each level defines

- **Core:** `brand`, `family`, `chassis`, `variants`; per variant `name`,
  `cpu`, `match.dmi`, `refused`, `untested`, `ec`, `bios`, `patches`; in `ec`
  (`$defs/ec`) `versions`, `registers`, `modes`, `mode_cycle`,
  `cpu_power`, `gpu_power`, `cpu_temp_limit`; in `bios` (`$defs/bios`)
  `versions`, `cpu_power`; the shared `$defs` (`byte`, `register`, `field`,
  `register_field`, `versions`, `patch`, and the capability blocks).
- **Chassis (for example `uniwill`):** the `config/chassis/uniwill.yaml` file itself;
  `match.chassis.project_id`; in `ec`, `fan_curve` (with its `switch`,
  optional `latch`, and `mode_tables` of 16 `[up, down, duty]` slots); in
  `bios`, `gpu_mode` (UEFI variables).
- **Brand (for example `eluktronics`):** what the brand makes for a family
  beyond the laptop: the family's `dock`.

### Capability blocks and routes

A capability that differs between machines in how it's set, not in what
it is, has one block in core.yaml's `$defs`, the same on every variant:

- The part the page shows: labels, descriptions, ranges, a note. The UI
  takes these from the server and never names a machine.
- `via:`, one of a fixed list of routes, and that route's own part:

| Block | Routes |
|---|---|
| `cpu_power` | `smu` (ryzen_smu commands per limit), `ec` (a latch, then a register per limit; `half_scale` for a register stored at half) |
| `gpu_power` | `ec` (a latch and a control byte), `driver` (the chassis driver's attribute, such as uniwill-laptop's `ctgp_offset`, where the machine's file in `patches/` claims it) |
| `cpu_temp_limit` | `ec` (one register: an offset field and an enable field) |

A block names a route the schema doesn't know, or leaves its route's part
out, and the variant isn't loaded. The loader then checks what the schema
can't: a route names exactly the block's limits, every register and field
it names is the variant's, and every range runs the right way round.

### Rules

- Every field has a type, and unknown fields are rejected (above).
- Every field has a `description`, which is the documentation of the
  format. A test walks all three levels and fails on any property, `$defs`
  entry or array `items` without one.
- Versions must be strings. PyYAML loads an unquoted `versions: [1.50]` as
  the float `1.5` and `cpu_vendor: no` as `False`; the schema rejects both.
- Names are keys, numbers are values. Register and mode names are map keys;
  byte values never are, so a mode's extra readings are a list
  (`reads: [0x10]`), not `{0x10: beast}`. PyYAML turns `0x10` into the
  integer key 16, and JSON Schema skips non-string keys without checking
  them (tested).
- Duplicate keys are an error. PyYAML keeps the last of two equal keys
  without a warning (tested with `{0x10: beast, 16: office}`), so the loader
  uses a safe loader that refuses them, and any key that isn't a string.
- A file sits where its names say: `config/brands/<brand>/<family>.yaml`,
  by their slugs (lower case, spaces as dashes).
- A register is `{addr, access}`, `access` being `ro` or `rw`, with optional:
  - `length` for a table of bytes (the fan tables);
  - `width` and `endian` for one value longer than a byte;
  - `fields`, each `{bit, width}` (width defaults to 1), for named bits and
    bit ranges. Overlapping fields in one register are an error, and so is
    a field that doesn't fit its register;
  - `description`, on the register or a field.

  No two registers may share a byte, tables included: the write guard goes
  by name, and an `ro` name for an `rw` byte would guard nothing.
- A mode is `{value, reads, label, description}`, `label` being its name in
  the UI. `value` is what selects it; the
  class decides what that means (a register byte on Uniwill, a WMI argument
  elsewhere). `value` always reads back as that mode; `reads` lists other
  values the firmware reports for it. A value claimed by two modes is an
  error.
- `match.dmi` maps a DMI field to its accepted exact strings. Every listed
  field must match one of its strings. A firmware flash that changes a
  listed string leaves the machine unidentified, and read-only, until the
  YAML lists the new string.

### Excerpt of `config/schema/core.yaml`

```yaml
$schema: https://json-schema.org/draft/2020-12/schema
$id: urn:openchassis:schema:core
title: A machine family
description: >
  Static facts about one family of machines: how to identify each variant,
  the firmware its data was measured on, and its registers and values.
  No steps and no Python; the variant's class in vendors/ holds those.
type: object
required: [brand, family, chassis, variants]
properties:
  brand:
    description: Who sells the machine. First part of the variant key.
    type: string
  ...

$defs:
  byte:
    description: A value of one EC register, 0x00 to 0xFF.
    type: integer
    minimum: 0
    maximum: 255

  mode:
    description: One firmware performance mode.
    type: object
    additionalProperties: false              # one level owns it whole
    required: [value, label, description]
    properties:
      value:
        description: >
          What selects this mode. It also reads back as this mode. The
          variant's class decides how it is written.
        type: integer
      reads:
        description: >
          Other values the firmware reports for this mode, such as the value
          it holds after boot. Read only; never written.
        type: array
        items: { $ref: "#/$defs/byte" }
        uniqueItems: true
      label:
        description: The mode's name in the UI.
        type: string
      description:
        description: What the mode does on this machine, as measured. Shown in the UI.
        type: string
      refused_on:
        description: >
          The power sources the firmware won't take this mode on, as
          measured. Left out, every source takes it.
        type: array
        items: { enum: [ac, usbc, battery] }
```

The full file is `config/schema/core.yaml`.

## Firmware versions

A variant's data is split by the firmware that owns it, since the two
update separately:

- `ec`: what the EC firmware owns. Registers, their meaning, the modes,
  the fan tables, the GPU power registers, the defaults written to them.
- `bios`: what the BIOS owns. The UEFI variables (`gpu_mode`) and the SMU
  firmware it carries (`cpu_power`).

Identity (`name`, `cpu`, `match`, `peripherals`) stays at the variant's
top level: it doesn't change with firmware.

1. **Each section has `versions: [min, max]`,** both included. One item
   means min = max. `-1` for either means no limit on that side.
2. **Versions compare as versions,** with natsort: runs of digits by value,
   the rest as text. So `1.9` < `1.50` and `N.1.9ELUK` < `N.1.11ELU08`.
   Quote them: YAML reads an unquoted `1.50` as the number 1.5.
3. **Patches are per section:** `patches: {ec: [...], bios: [...]}`. Each
   patch has its own `versions` and the fields that differ there.
4. **Picking the data,** each section on its own firmware's version
   (`/sys/class/dmi/id/ec_firmware_release`, `bios_version`):
   - in the section's `versions`: the section as written;
   - in a patch's `versions`: the section with that patch on top;
   - neither, or unreadable: the section as written, flagged unverified.
     The service holds until the owner answers (see "The startup gate"
     below). The runtime checks in the class (for example waiting for a
     mode record to follow the mode) still catch firmware that doesn't
     respond.
   So a BIOS update leaves the EC data verified, and the other way round.
5. **Merging:** nested maps merge one key at a time. Lists (`mode_cycle`,
   `reads`) are replaced as a whole. Each patch applies to its section only.
   Patches never build on each other, so their order doesn't matter.
6. **Turning something off on a firmware:** a patch sets `access: ro`.
   Removing keys isn't supported.
7. **The loader rejects:**
   - A patch field that isn't in its section (a patch changes, never adds).
   - Two ranges of one section that overlap, the section's own included.
   - A range whose min is above its max.
   - A section, with a patch applied, that fails its schema or the rules.

There is no per-register `verified:` field. Anything in a section counts as
measured on its versions or its patch's, and git history records when.
Adding a firmware version means measuring it, then either widening the
section's range (nothing changed) or adding a patch.

### The startup gate

`engine/core/gate.py` decides at start, before the services run:

| The machine | The app shows | The service |
| --- | --- | --- |
| matched, every part on a measured range or a patch | nothing | runs |
| matched, a part unverified | Ignore, Ignore Once, Exit | held until answered |
| no variant matches, or refused | "This device is not supported", then closes | held |
| couldn't decide: config/ or a class broken, the chassis unreadable | what went wrong, Try again | held |

- **Ignore** keeps the answer in the machine's store (`/var/lib/openchassis/openchassis.db`),
  for this variant and the unverified versions only. A later firmware asks
  again. The owner takes responsibility for what is written.
- **Ignore Once** runs it until the service restarts.
- **Exit** closes the app and leaves the service held.

While held, the server still answers the app: reads work, and every POST
except `/api/gate` gets 423. `openchassis apply` from the command line asks the
same question and refuses while it's held; Ignore Once doesn't carry over
to it. The last two rows are decided again each time the app asks, since
the machine can be unreadable for a moment at boot. `Detected.checked` tells
them apart: False when a fault, not the machine, kept it from deciding.

### A refused variant, and an untested one

`refused: <why>` marks a variant whose data can't be trusted to write. It's
recognised, so the app shows its name, reads sensors and explains why
nothing can be changed, but it gets no class and nothing is written. No
variant is refused today.

`untested: <why>` marks a variant whose data was measured on the machine,
but whose class hasn't been run on one. It's supported like any other:
it has a class and is written to. The status reports the reason
(`/api/status`, `machine.untested`), the page shows it in a banner, and
the brand's README warns.

## The classes

```python
# vendors/protocols.py
class MachineProtocol(ABC):
    CAPABILITIES: frozenset[str] = frozenset()     # declared by each class

    def __init__(self, data: VariantData): ...     # the merged, validated YAML

    name: str
    firmware: FirmwareStatus                       # base, patch, or unverified

    def supports(self, capability: str) -> bool:
        return capability in self.CAPABILITIES

    # modes
    def modes(self) -> list[str]: raise Unsupported          # in mode_cycle order
    def current_mode(self) -> str | None: raise Unsupported
    def apply_mode(self, mode: str) -> None: raise Unsupported
    # and likewise for each later capability: fan_boost, power_limits,
    # fan_curves, gpu_mode, ...
```

A variant class, cut down from `vendors/brands/eluktronics/hydroc16/g2.py`:

```python
from vendors.chassis.uniwill import ec
from vendors.generic import uefi

@variant("eluktronics/hydroc-16/g2-amd-ryzen_9955hx3d-nvidia-rtx_5090")
class G2(MachineProtocol):
    CAPABILITIES = frozenset({"modes", "gpu_mode"})

    def __init__(self, data):
        super().__init__(data)
        self.ec = ec.EC(data.chassis, data.registers)     # transport + write guard
        self.uefi = uefi.Variables()

    def apply_mode(self, mode):
        value = self.data.modes[mode].value
        self.ec.write("mode", value)
        mask = self.ec.mask("mode_record", "beast", "office")
        self.ec.wait_for("mode_record", mask, value & mask, timeout_s=2)
```

- For every name in `CAPABILITIES`, the loader checks that the class
  overrides that capability's methods, and the other way round.
- Shared code is composed in, not inherited: a chassis transport, a
  generic helper, a procedure shared by some models (named for what it
  does, not for a model).
- At startup the loader imports every module under `vendors/` so `@variant`
  registers the classes, then checks both directions: every variant not
  `refused` has a class, and every class has a variant.

## Identification

1. The loader matches `match.dmi` against `/sys/class/dmi/id`. That narrows
   the candidates to variants of one or more chassis.
2. For each candidate chassis, its package reads what `match.chassis` needs
   (on Uniwill, the project ID at `0x0740`) through its own transport.
3. Exactly one variant must match. None, or more than one, gives the
   unidentified machine: read-only, nothing written. A chassis that can't
   be read (for example, acpi_call not loaded) matches nothing: DMI alone
   isn't enough, since a firmware flash can blank DMI strings and can't
   change what the chassis reports.
4. A broken config (schema error, missing class) is treated the same way:
   the daemon starts, the machine is unidentified and read-only, and
   `/api/status` carries the error.

## The write guard

`ec.write(name, value)` resolves `name` through the merged `registers:` map
and refuses anything that isn't `access: rw`. Writing by address is not
offered to classes. The transport underneath checks too: its allow-list is
the addresses of the variant's `rw` registers, and a transport built
without one is read-only. Diagnostic scripts keep a narrow raw route by
address with their own allow-list. The engine has no EC object of its own.

## The kernel driver

The kernel ships a driver for a chassis (for Uniwill, `uniwill-laptop`),
but it doesn't know every machine built on it. OpenChassis doesn't carry a
copy of the driver. It carries only what the
driver lacks, and builds the stock source plus those additions for each
kernel.

**Declared at the chassis level.** The chassis file has a
`driver:` block: the module's name, where its source is (a git repository
and the path in it), and which registers the driver writes for each of its
feature flags, and always. The source is fetched at the tag of the kernel
being built (`v7.3.8` for `7.3.8-300.fc45.x86_64`), never a pinned ref: the
driver uses kernel-internal APIs, and source from another kernel may not
build.

**Additions are C in `patches/`.** The stock DMI table is a `static` array,
so nothing outside the file can add to it, and the driver has no API to
register a machine. So:

- `patches/chassis/<chassis>/hook.patch` adds two `#include "machines.h"`
  lines to the driver: one before the DMI table, one inside it. It anchors
  on the line that opens the table; if upstream changes that line the build
  fails loudly.
- `patches/chassis/<chassis>/machines.h` defines `UNIWILL_MACHINE(id, name,
  MATCH(...), flags)` twice: as a feature descriptor at the first include,
  and as a DMI entry at the second.
- `patches/brands/<brand>/<family>-<variant>.h`, named from the variant key,
  holds exactly one `UNIWILL_MACHINE(...)` call, using only the driver's
  own `UNIWILL_FEATURE_*` and `DMI_*` names. It's a `.h` because only code
  included into `uniwill-acpi.c` can reach its `static` table.
- The build includes only the detected variant's file, so a broken file of
  another brand can't break it.

A variant without a brand file relies on the stock driver, if the stock
driver knows it. A flag in a brand file is a claim that the driver may
touch those registers on this machine, so it needs the same evidence as an
`rw` register. Each brand file is the patch to send upstream; once the
stock driver matches the machine, the file is deleted and nothing is
built.

**Built by DKMS at kernel-install time.** `make install` reads the config,
detects the variant once, and installs a DKMS package holding the hook,
`machines.h`, and a `machines.list.h` that includes the variant's file. On
each kernel install, `40-dkms.install` runs before `50-dracut.install`; the
package's `PRE_BUILD` fetches the stock source for the kernel being built
(`$kernelver`, not the running one), applies the hook, and DKMS builds and
signs the module. The module isn't needed in the initramfs. When the fetch
fails (an offline kernel update), the build fails, the stock module loads,
and doesn't bind the machine; `make repair` builds it later. Nothing is
compiled when OpenChassis starts.

**What's left out of the config comes from the driver.** A capability
resolves in this order:

1. The variant's class declares it, and implements it from YAML registers.
2. Otherwise the chassis's driver adapter (`vendors/chassis/uniwill/driver.py`,
   the only code that knows the driver's sysfs names) provides it, if the
   driver exposes it. The driver creates a sysfs file only for the
   features its flags claim, so the files say what it has.
3. Otherwise the kernel may offer it, the same on any machine: a
   `KernelAdapter` in `VariantData.kernel` (`vendors/loader.kernel_adapters`).
   `vendors/generic/cpufreq.py` offers `cpu_freq`, the CPU's frequency
   range, through cpufreq's `scaling_min_freq` and `scaling_max_freq` on
   every policy. The kernel holds them within each core's own range and
   puts them back at boot.
4. Otherwise the machine doesn't have it.

The Uniwill adapter, for example, offers `toggles` (the platform
attributes), `charge_modes` (`charge_types`), `charge_limit`
(`charge_control_end_threshold`) and `sensors` (the hwmon temperatures and
fans). It writes through sysfs, never
to the EC, so the driver's cache and resume restore stay right. Its answers
are live: binding the driver later makes them appear without a restart.

`machine.source(capability)` says which: `"config"`, `"driver"`,
`"kernel"`, or None.
When the chassis declares a driver and it isn't bound, the capabilities it
could provide report `machine.unavailable(capability)` (for example "needs
the uniwill-laptop driver, which isn't bound") rather than vanishing.

A variant's EC section can list `withheld` capabilities: ones the driver or
the kernel offers that the firmware ignores, as measured, each with why.
`source()` is None for them and `unavailable()` gives that reason, so no
control is shown that does nothing: a variant whose firmware charges to
full in every charging mode withholds `charge_modes`.

**The flags are a kernel's vocabulary.** The kernel renamed and added
`UNIWILL_FEATURE_*` flags across releases: 7.0 and 7.1 lack the sensor,
fan and battery flags, and 7.2 lacks `AC_AUTO_BOOT`. The chassis file's
`writes` map and the brand files in `patches/` are written against 7.3, so
on an older kernel the build fails loudly rather than guessing. `tools/
driver_check.py <tag>` fetches a release and checks the hook, the `writes`
map and every machine file against it (`--build` also compiles them): run it
against each new stable tag, and before a release.

**Defining a register means owning it.** The driver keeps its own copy of
the registers it writes and puts them back after every resume, from its
cache or its own record. A write from OpenChassis to one of them lasts
until the next suspend. So the loader refuses a variant whose YAML marks
`rw` a register its brand file's flags (or the driver, always) write. To
take a feature over from the driver, drop its flag in the brand file, then
define its registers. Read-only overlap is allowed.

## The engine

```python
m = machine.get()                    # engine/core/machine.py: loader.detect(), kept
if m is not None and m.supports("modes"):
    m.apply_mode("office")
```

- `engine/core/hardware.py` gates each feature on `machine.supports(...)`.
  `FEATURE_KEYS` maps a capability to its keys in a saved profile.
- `/api/status` reports the machine's name, capabilities and firmware
  status. `/api/gate` reports whether the service is held and why, and
  takes the owner's answer (see "The startup gate").
- Generic concepts stay in the engine: presets and the button cycle, the
  fan-curve editor and its validation. They get their numbers from the
  variant's `defaults`, and are hidden on a machine without the capability.
- Operating-system checks stay in the engine: the GPU mode's `preflight`
  (Xorg pins, env vars, modeset) and topology. Only the UEFI read and write
  are the vendor class's.
- A test enforces that nothing under `engine/` imports anything under
  `vendors/` except `vendors.protocols`, `vendors.loader`, the records in
  `vendors.models`, and `vendors.compat`. It also fails on a vendor name, a
  USB id or UUID string, or a hex number wider than a byte in the engine's
  code: those belong in `config/` or `vendors/`.

### Peripherals

The devices beside the EC come from `config/` too, through
`machine.peripherals()` (a `Peripherals` record on `VariantData`):

| Field | From | What the engine gets |
|---|---|---|
| `keyboard` | the variant's `peripherals.keyboard` | a `KeyboardSpec`: USB ids, the matrix layout, the white-balance table. The ITE 8291 driver stays in the engine (`engine/lighting/keyboard.py`, from kbctrl) and is handed the spec |
| `lightbar` | the variant's `peripherals.lightbar` | a `LightbarAdapter` from `vendors/components/` for its `controller` |
| `panel` | the chassis's `panel_profile` | a `PanelProfile`: the ICC server's URL and what to call it |
| `dock` | the family's `dock` | a `DockAdapter` from the brand's package (`vendors.brands.<brand>.dock()`) |

A machine that `config/` has no entry for gets none of them, so its
keyboard lighting, light bar and dock are off. Before the machine is
identified (the light bar is restored at boot, maybe before acpi_call
loads), `machine.peripherals()` falls back to the one variant its DMI
strings name, unless that variant is refused.

The modules a chassis needs besides its driver (acpi_call for Uniwill) are
its driver block's `requires`, which the doctor checks.

## Capabilities and accessories

- **The capability set is open.** A new capability is new methods in
  `protocols.py`, implemented by the classes that support them, mostly
  composing `generic/` helpers (powercap, amd-pstate, NVIDIA, the AMD SMU in
  `generic/ryzen_smu.py`).
- **Power and fan capabilities:** `fan_boost`, `fan_curve`, `cpu_power`
  and `gpu_power`.
  - The engine, its tests and the UI handle all four.
  - The last three are groups the user takes from the firmware one at a
    time. Each has a `release_*` method that hands it back.
  - Groups can share firmware state. Where two share a latch, neither
    group's release clears it while the other holds it.
- **Not everything is the laptop.** The cooling dock speaks Bluetooth LE,
  runs in its own thread in the server (`engine/dock/service.py`) and needs
  `bleak`, which most machines don't have. Its frames are its brand's
  (`vendors/brands/eluktronics/lpp.py`) and its data the family's `dock:`;
  the link stays the engine's. A second dock, or one shared between brands,
  would move to `vendors/components/`. What the dock cools with is its data
  too (`cooling: { id: water, label, icon }`), and which Bluetooth device is
  the dock is its adapter's `is_dock(name)`. The engine knows only "air"
  (no dock) and "the dock's".

## Testing

- **Recorded behaviour.** For a machine on hand, the exact EC and UEFI
  writes for each mode and each GPU mode, and what each reading decodes to,
  are pinned (`tests/machines/test_g2_recorded.py`). The machine is faked at
  the operating system only (`tests/machines/fake_machine.py`:
  `/proc/acpi/call`, efivarfs, DMI, the driver's sysfs), so the code under
  test can move freely: a change that moves code is correct when these pass
  with only their ADAPTER block edited.
- **The loader:** a test validates every file under `config/`, plus one test
  for each rejection rule above, with small fixture files.
- **The schemas:** each is valid JSON Schema 2020-12, and every field at
  every level has a `description`.
- **Classes:** tested against the faked machine, one test file per
  variant class (`tests/machines/test_<variant>_class.py`).
- **The import boundary** described above
  (`tests/engine/test_vendor_boundary.py`).

## Dependencies

PyYAML, `jsonschema` (4.18 or later, for 2020-12 and `referencing`) and
natsort (firmware version ranges). Each distribution's package names are in
its `install/<distribution>.py`, and the installer prints that
distribution's command when one is missing. CI installs them,
`pyproject.toml` lists them, and a test keeps them to `vendors/loader.py`,
which checks for them before loading (natsort is imported by the version
ranges only when one is compared): without them the daemon still starts,
with the machine unidentified. `make-bundle.sh` ships `vendors/` and
`config/`, and `bundle_smoke.py` checks that the bundled config loads.

## Adding a machine

1. Measure it. Nothing is written that hasn't been measured on that model
   and firmware (`config/brands/README.md`).
2. Add a variant to its family's brand file, or a new brand file, with its
   identity, firmware versions, registers and capability blocks. A new
   chassis or brand adds its schema under `config/schema/` and its package
   under `vendors/`.
3. Add the variant's class under `vendors/brands/<brand>/<family>/`,
   registered with `@variant` under its key, composing the chassis's
   routes.
4. If the stock kernel driver doesn't know the machine, add its file under
   `patches/brands/<brand>/` (see [The kernel driver](#the-kernel-driver)).
5. Record what it gets written in a test, as above.

A feature on a machine already described goes the same way: measure, add
the registers and data to the brand file, then the code.

## Still open

- `/api/status` still carries a `model` block beside `machine`
  (`engine/core/machine.py`, `legacy_summary()`). The page's banners read
  its `ec_writes`; once they read `machine` and its capabilities, it goes.
- DKMS building the driver at kernel install is emulated in tests, but
  hasn't been seen on a real kernel update.

## Decided against

- **Choosing an implementation per feature in YAML.** It splits one
  machine's behaviour across files and puts Python names in data. One
  class per variant instead.
- **Version ranges and comparators.** It's unclear what `>= 1.60` should
  mean for firmware that changes register meanings. Exact matches only.
- **A `verified:` list on each register.** The base firmware and the
  patches record the same thing with less repetition.
- **Registers in the chassis file.** Their meaning differs between models
  on the same chassis.
- **A schema version field.** Config and code ship together in one repo;
  git keeps them in step.
- **Signing or ownership checks on config files.** A warning in
  `config/brands/README.md` is enough.
