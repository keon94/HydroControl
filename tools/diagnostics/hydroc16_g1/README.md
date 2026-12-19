# HYDROC-16 G1 diagnostics

This folder is the research record for the HYDROC-16 G1: Intel, with EC project ID `0x19`
at `0x0740`. Everything here was run on, captured from, or written about that
machine.

- **Probes** (`*.py`, `*.sh`, `*.ps1`): one-off questions put to the G1's EC,
  BIOS, fans, charger and keyboard.
- **Captures** (`*.json`, `*.csv`, `*.txt`, `*.html`): what those probes
  recorded.
- **Findings** (`*.md`): what was concluded from them. Some examples:
  - [EC-FIRMWARE-FINDINGS](EC-FIRMWARE-FINDINGS.md);
  - [CHARGE-CEILING-TRIGGER-CHAIN](CHARGE-CEILING-TRIGGER-CHAIN.md);
  - [TCC-SERVICE-FINDINGS](TCC-SERVICE-FINDINGS.md);
  - [BIOS-SETUP-OFFSETS](BIOS-SETUP-OFFSETS.md).

None of it is needed to run the app.

## Do not run these on a G2

The G2 (AMD, project ID `0x1A`) puts different things at many of the same
addresses. A G1 finding is a hypothesis about a G2 until it has been measured
there.

The scripts that write the EC directly refuse to run on anything but a G1:

- `ec_poke.py`
- `tdp_latch.py`
- `charge_ctrl_watch.py`
- `charge_profile_probe.py`
- `../../charge_path_probe.py`, which still ships

Each one reads `0x0740` before its first write and exits unless it reads
`0x19`. The probes that write through `vendors.chassis.uniwill.ec` are held by that module's
model check instead.

Run them from anywhere. They find the repository root from their own path:

```bash
sudo python3 tools/diagnostics/hydroc16_g1/ec_poke.py read 0x0740
```
