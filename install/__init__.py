# SPDX-License-Identifier: MIT
"""HydroControl's installer, as a package. Run it through the Makefile:

    make check      make install      make repair

install.py   the steps common to every distribution
repair.py    make repair: fix what doctor finds broken
deploy.py    the root-owned copy in /opt that the installed system runs
platform.py  the interface a distribution implements
arch.py, fedora.py, opensuse.py   the implementations, chosen at run time

Always run as `python3 -m install` from the checkout's root, never as a file:
running a file from this directory would put it first on sys.path, and
platform.py would shadow the standard library's `platform`.
"""
