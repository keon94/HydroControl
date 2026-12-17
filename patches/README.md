# patches/

What HydroControl adds to kernel drivers, compiled into them. Everything
here is **GPL-2.0-or-later**, unlike the rest of the repository (MIT),
because it is built into GPL drivers; `LICENSE` here governs it. Nothing may
be copied from here into the MIT tree.

```
chassis/<chassis>/   the hook into the stock driver, and the glue that
                     defines what a brand file may say
brands/<brand>/      one file per variant, named <family>-<variant>.h from
                     the variant key: eluktronics/hydroc-16/g2-amd-ryzen_9955hx3d-nvidia-rtx_5090
                     -> brands/eluktronics/hydroc-16-g2-amd-ryzen_9955hx3d-nvidia-rtx_5090.h.
                     The key names an entry's first CPU and GPU models, so
                     listing more models keeps the file's name.
```

A brand file is one `UNIWILL_MACHINE(...)` call: the DMI match and the
driver's feature flags. Each flag lets the driver touch registers on that
machine, so it needs the evidence an `rw` register in `config/` needs. The
loader refuses a variant whose config marks `rw` a register its flags give
the driver.

The driver source isn't here: DKMS fetches the stock source for each
kernel it builds for, and applies these. See `docs/declarative-vendors.md`,
"The kernel driver". Once the stock driver knows a machine, its brand file
is deleted.
