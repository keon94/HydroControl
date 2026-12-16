# SPDX-License-Identifier: MIT
# HydroControl. The logic lives in the install/ package; this only hands off.
#
#   make check      verify prerequisites, change nothing
#   make install    build + install the driver, units and app (asks for sudo);
#                   an unchanged driver isn't rebuilt (REBUILD=1 forces it)
#   make repair     fix what doctor finds broken (asks for sudo)
#   make doctor     check the install and the hardware, change nothing (asks for sudo)
#
# The distribution is detected from /etc/os-release. To override it:
#   make install DISTRO=fedora      (arch, fedora, opensuse, generic)
#
# -E and -s: root ignores PYTHONPATH and every user's site-packages, so what
# runs is this checkout and the system Python, nothing else.

PYTHON := python3
SUDO   := $(if $(filter 0,$(shell id -u)),,sudo)
RUN    := $(PYTHON) -E -s -m install $(if $(DISTRO),--distro $(DISTRO)) $(if $(REBUILD),--rebuild)

.PHONY: install check repair doctor

install:
	@$(SUDO) $(RUN) install

check:
	@$(RUN) check

repair:
	@$(SUDO) $(RUN) repair

# Root reads the EC and the RGB devices; without it those checks can't run.
doctor:
	@$(SUDO) $(PYTHON) -E -s -m hydroc.cli doctor
