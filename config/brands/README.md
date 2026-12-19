# Machine data

These files tell OpenChassis what each machine is and what it may write to
it: register addresses, which of them are writable, the values that select
each mode, and the firmware that was measured. The daemon runs as root, and
acts on what is here.

**A wrong address or value here is written to your machine's firmware.**
Before changing anything:

- Write nothing you haven't measured on that exact model and firmware. Two
  models with the same chassis can put different things at the same
  address.
- Keep `access: ro` on everything you haven't measured writing. Only `rw`
  registers can be written, and nothing else stops a bad write.
- `variants:` is a list, one entry per build: its model, the makers of
  its CPU and GPU, and the CPU and GPU models that share its data
  (`model`, `cpu_vendor`, `cpu_models`, `gpu_vendor`, `gpu_models`), the
  measured ones first. No machine may fit two entries. A listed model
  gets the entry's data written to it, so add one to a list only once
  you've measured it's the same; if anything differs, give it an entry
  of its own.
- Mark a variant `refused: <why>` when its data can't be trusted to write.
  It's recognised but never written to. A variant whose data was measured
  but whose class hasn't been run on one is `untested: <why>` instead: it
  is written to, and the app warns.
- A variant's data is in two sections, `ec` and `bios`, by the firmware
  that owns it, each with the `versions: [min, max]` it was measured on
  (one item is min = max; -1 is no limit). Versions compare as versions:
  1.9 is below 1.50.
- Add a firmware version by measuring it, then widening the section's
  range if nothing changed, or adding a patch under `patches: {ec: [...],
  bios: [...]}` with its own versions and what differs.

The devices beside the EC are here as well: a variant's `peripherals`
(keyboard lighting and light bar: USB ids, the key matrix, the keyboard's
white balance) and a family's `dock`. A device's `controller` names the code
in `vendors/` that drives it; a machine without an entry has that device
switched off. These are sent over USB or Bluetooth, not into the EC, but a
wrong USB id still sends a lighting packet to whatever device has it.

A file that fails its schema makes the machine unidentified, and nothing is
written until it's fixed. The schemas in `config/schema/` describe every
field. `uv run python -m unittest tests.machines.test_config` checks the files.
