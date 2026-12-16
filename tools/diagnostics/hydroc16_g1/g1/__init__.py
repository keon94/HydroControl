# SPDX-License-Identifier: MIT
"""The G1's register code, frozen for the research scripts beside it.

The HYDROC-16 G1 is refused at run time (config/brands/eluktronics/
hydroc-16.yaml has no base_firmware for it) and the engine no longer carries
any of this. What remains is what the scripts in this directory were written
against: the EC helpers (ec), the fan-table register code (fancurve), the
mode sequence (modes) and the kernel's TCC readers (tcc). The EC object here
refuses every write, so none of it can reach a machine.
"""
