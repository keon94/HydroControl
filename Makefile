# SPDX-License-Identifier: MIT
# HydroControl. The logic lives in the install/ package; this only hands off.
#
#   make check      verify prerequisites, change nothing
#   make install    build + install the driver, units and app (asks for sudo);
#                   an unchanged driver isn't rebuilt (REBUILD=1 forces it)
#   make repair     fix what doctor finds broken (asks for sudo)
#   make doctor     check the install and the hardware, change nothing (asks for sudo)
#   make clients    regenerate the daemon's API clients (web/client, desktop/client) if its
#                   routes changed; never as root (install runs it first)
#   make web        type-check, lint and build the page (web/ -> web/dist); never as
#                   root (install runs it first)
#
# The distribution is detected from /etc/os-release. To override it:
#   make install DISTRO=fedora      (arch, fedora, opensuse, generic)
#
# -E and -s: root ignores PYTHONPATH and every user's site-packages, so what
# runs is this checkout and the system Python, nothing else.

PYTHON := python3
SUDO   := $(if $(filter 0,$(shell id -u)),,sudo)
RUN    := $(PYTHON) -E -s -m install $(if $(DISTRO),--distro $(DISTRO)) $(if $(REBUILD),--rebuild)

.PHONY: install check repair doctor clients web

install: web
	@$(SUDO) $(RUN) install

# The clients come from npm and PyPI generators, so they are made as you, not
# root: under `sudo make install` this hands back to the user sudo came from,
# in a login shell (theirs: their PATH, with uv on it). Unchanged routes make
# it a no-op (api/generate.py). A tree that isn't a checkout (a bundle)
# or has no uv uses the clients it has: the suite keeps them current.
ifeq ($(shell id -u),0)
clients:
	@if [ -n "$(SUDO_USER)" ] && [ "$(SUDO_USER)" != root ]; then \
	  sudo -u "$(SUDO_USER)" -i sh -c 'cd "$(CURDIR)" && make clients'; \
	else echo "clients: not made as root; using the ones this tree has"; fi
else
clients:
	@if [ ! -e .git ]; then echo "clients: not a git checkout; using the ones this tree has"; \
	elif ! command -v uv >/dev/null; then echo "clients: uv isn't installed; using the ones this tree has"; \
	else uv run -q --group clients python -m api.generate; fi
endif

# The page is built the same way: as you, from npm's packages, never as
# root. A tree without npm (a bundle) serves the dist/ it has, which the
# suite keeps current (tests/ui/test_web_build.py). npm ci only when the
# lockfile changed since node_modules was made.
ifeq ($(shell id -u),0)
web: clients
	@if [ -n "$(SUDO_USER)" ] && [ "$(SUDO_USER)" != root ]; then \
	  sudo -u "$(SUDO_USER)" -i sh -c 'cd "$(CURDIR)" && make web'; \
	else echo "web: not built as root; serving the dist/ this tree has"; fi
else
web: clients
	@if [ ! -e .git ]; then echo "web: not a git checkout; serving the dist/ this tree has"; \
	elif ! command -v npm >/dev/null; then echo "web: npm isn't installed; serving the dist/ this tree has"; \
	else cd web && { [ node_modules/.package-lock.json -nt package-lock.json ] \
	  || npm ci --silent --no-audit --no-fund; } && npm run -s verify; fi
endif

check:
	@$(RUN) check

repair:
	@$(SUDO) $(RUN) repair

# Root reads the EC and the RGB devices; without it those checks can't run.
doctor:
	@$(SUDO) $(PYTHON) -E -s -m hydroc.cli doctor
