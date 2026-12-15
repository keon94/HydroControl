# SPDX-License-Identifier: MIT
# HydroControl. The logic lives in the install/ package; this only hands off.
#
#   make check      verify prerequisites, change nothing
#   make install    build + install the driver, units and app (asks for sudo)
#   make repair     fix what doctor finds broken (asks for sudo)
#
# The distribution is detected from /etc/os-release. To override it:
#   make install DISTRO=fedora      (arch, fedora, opensuse, generic)
#
# -E and -s: root ignores PYTHONPATH and every user's site-packages, so what
# runs is this checkout and the system Python, nothing else.

PYTHON := python3
SUDO   := $(if $(filter 0,$(shell id -u)),,sudo)
RUN    := $(PYTHON) -E -s -m install $(if $(DISTRO),--distro $(DISTRO))

.PHONY: install check repair

install:
	@$(SUDO) $(RUN) install

check:
	@$(RUN) check

repair:
	@$(SUDO) $(RUN) repair
