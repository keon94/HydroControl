# Machine data

These files tell HydroControl what each machine is and what it may write to
it: register addresses, which of them are writable, the values that select
each mode, and the firmware that was measured. The daemon runs as root, and
acts on what is here.

**A wrong address or value here is written to your machine's firmware.**
Before changing anything:

- Write nothing you haven't measured on that exact model and firmware. Two
  models with the same chassis put different things at the same address:
  `0x0786` is the G1's CPU temperature limit and a fan default on the G2.
- Keep `access: ro` on everything you haven't measured writing. Only `rw`
  registers can be written, and nothing else stops a bad write.
- Don't add `base_firmware` to a variant whose data you can't check on that
  firmware. Without it the variant is recognised but never written to,
  which is why the G1 has none.
- Add a firmware by measuring it, then adding a patch (which may be empty
  if nothing changed). Firmware matches exactly; there are no ranges.

The devices beside the EC are here as well: a variant's `peripherals`
(keyboard lighting and light bar: USB ids, the key matrix, the keyboard's
white balance) and a family's `dock`. A device's `controller` names the code
in `vendors/` that drives it; a machine without an entry has that device
switched off. These are sent over USB or Bluetooth, not into the EC, but a
wrong USB id still sends a lighting packet to whatever device has it.

A file that fails its schema makes the machine unidentified, and nothing is
written until it's fixed. The schemas in `config/schema/` describe every
field. `uv run python -m unittest tests.machines.test_config` checks the files.
