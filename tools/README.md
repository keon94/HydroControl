# tools/

These are standalone scripts for looking at a machine. None of them is part of the daemon or
the app. Run them from anywhere: each one puts the repository root on
`sys.path` itself.

```bash
sudo python3 tools/compat_probe.py --save mine.json
```

## What ships

`make-bundle.sh` copies every `tools/*.py` into the bundle. Anything at this
level should be worth handing to someone with a machine we don't have.
Examples:

| Script | What it answers |
|---|---|
| `compat_probe.py` | Is this Uniwill-chassis laptop close enough to a described machine to try? |
| `baseline_capture.py` | The Linux reference that a Windows capture diffs against |
| `ec_state_capture.py` | A snapshot of every register that governs power and fans |
| `ec_dump.py` | The EC register space, through the firmware's own ACPI accessors |
| `efivar_capture.py` | Every EFI variable, plus a diff of two snapshots |
| `kb_identity.py` | Which keyboard panel this is |
| `lb_set_color.py` | Sets the chin lightbar from a script |
| `power_saver_probe.py` | What each power-saving lever is worth on this machine |
| `shadow_probe.py` | Does the EC's charge-limit code run? |
| `charge_path_probe.py` | Compares the two charge-threshold write paths (**G1 only**, see below) |
| `driver_check.py` | Checks `patches/` against the stock kernel driver at a tag; fetches, never writes |
| `ec_image_scan.py`, `ec_disasm.py`, `ifr_extract.py` | Offline: read firmware images, touch no hardware |

All but one of these either only read or write through `vendors.chassis.uniwill.ec`, which
refuses any write the identified model does not allow, or through a kernel
driver's sysfs file.

## diagnostics/

`diagnostics/<machine>/` holds the record of the research behind one machine:
- the probes;
- their captured output;
- the findings documents written from that output.

Nothing in it ships. Read it as evidence of what was learnt, not as a toolbox.

- [`diagnostics/hydroc16_g1/`](diagnostics/hydroc16_g1/README.md): the
  HYDROC-16 G1, where this project started.

## Raw EC writers

Some scripts send `ECRW`, `WKBC` or a WMI write through `/proc/acpi/call`
themselves, which goes around `vendors.chassis.uniwill.ec`'s model check. Every one of them was
written against the G1. Each therefore carries `refuse_unless_g1()`, which
reads the EC project ID at `0x0740` before the first write and exits unless it
is `0x19`.

`tests/tools/test_raw_writer_gate.py` finds every such write under `tools/`
and fails if one is not gated. A new raw writer for another machine needs its
own gate for that machine, not a copy of this one.
