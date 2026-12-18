#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Build a clean HydroControl bundle for beta testers.
# Excludes the Windows reference material and reverse-engineering artefacts —
# useful for development, ~760 MB, and irrelevant to running the app.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="${1:-/tmp/hydrocontrol-beta}"
rm -rf "$OUT"; mkdir -p "$OUT"

copy() { mkdir -p "$OUT/$(dirname "$1")"; cp -r "$DIR/$1" "$OUT/$1"; }

# The application: every module in the package, not a hand-kept list.
#
# The list was the bug. deps.py, kmod.py, fancurve.py, gpumode.py and found.py
# were each added to the package and each forgotten here -- five in a row, every
# one caught by the smoke test rather than by review, and only because the smoke
# test executes the entry points. A new module is not a new decision about
# whether to ship it; the package IS what ships.
#
# The machine classes and their data ship the same way: the engine reaches
# them through vendors/'s loader, which reads config/.
while IFS= read -r f; do copy "${f#"$DIR"/}"; done \
  < <(find "$DIR/hydroc" "$DIR/vendors" -name '*.py' -not -path '*/__pycache__/*' | sort)
copy config

# The interfaces: the page the daemon serves (web/), the desktop window, the
# tray and the shell plugins the installer adds (desktop/), each with its
# generated client; and the API they're made from (api/).
copy web
copy desktop
copy api

# What the kernel driver build adds to the stock source (GPL; see
# patches/README.md). The installer packages it for DKMS.
copy patches

# installer: the Makefile and the whole install package -- like hydroc, the
# package is what ships, not a hand-kept list of its files
copy Makefile
for f in "$DIR"/install/*.py "$DIR"/install/*.sh; do
  [[ -e "$f" ]] && copy "install/$(basename "$f")"
done
copy install/systemd

# docs
copy README.md; copy docs/DESIGN.md; copy LICENSE

# diagnostics testers are asked to run -- see "Diagnostic scripts" in README.md.
# Everything directly in tools/ ships, the same way the package does: a list
# of names went stale once. tools/diagnostics/ is research and stays home.
for f in "$DIR"/tools/*.py; do copy "tools/$(basename "$f")"; done

find "$OUT" -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null || true
find "$OUT" -name '*.pyc' -delete 2>/dev/null || true
# The TypeScript client's generator install (web/client): the clients ship
# generated, and nothing in a bundle makes them.
find "$OUT" -name node_modules -type d -prune -exec rm -rf {} + 2>/dev/null || true

# Stamp the build. An unlabelled tarball makes "are you on the build with the
# fix?" guesswork -- the one question version control exists to answer, thrown
# away at the last step. There are no tags yet, so the short commit plus date
# identifies a build exactly. A dirty tree is recorded as such: a bundle built
# from one corresponds to no commit, and a report against it cannot be trusted
# to match the commit it names.
COMMIT="$(git -C "$DIR" rev-parse --short=12 HEAD 2>/dev/null || echo unknown)"
CDATE="$(git -C "$DIR" log -1 --format=%cs 2>/dev/null || echo '')"
BRANCH="$(git -C "$DIR" rev-parse --abbrev-ref HEAD 2>/dev/null || echo '')"
if [[ -n "$(git -C "$DIR" status --porcelain 2>/dev/null)" ]]; then
  DIRTY=true
  printf '\n  ! working tree is dirty -- this bundle matches no commit\n' >&2
else
  DIRTY=false
fi
cat > "$OUT/build.json" <<JSON
{
  "commit": "$COMMIT",
  "dirty": $DIRTY,
  "date": "$CDATE",
  "branch": "$BRANCH",
  "built": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "source": "bundle"
}
JSON

# Verify before packaging. The manifest above is a hand-maintained list and two
# of its loops use `[[ -e ]] && copy`, so an unlisted module or a renamed source
# is skipped in silence -- which is exactly how hydroc's deps.py and kmod.py
# shipped missing and killed `doctor` on a tester's machine. Never tar a tree
# that has not been checked.
if ! python3 "$DIR/bundle_smoke.py" "$OUT"; then
  printf '\nRefusing to package a broken bundle.\n' >&2
  exit 1
fi

SUFFIX="$COMMIT"
[[ "$DIRTY" == true ]] && SUFFIX="$SUFFIX-dirty"
TAR="$OUT-$SUFFIX.tar.gz"
tar -czf "$TAR" -C "$(dirname "$OUT")" "$(basename "$OUT")"
printf '\nbundle: %s\n  size: %s\n files: %s\n build: %s\n' \
  "$TAR" "$(du -h "$TAR" | cut -f1)" "$(find "$OUT" -type f | wc -l)" \
  "$COMMIT$([[ "$DIRTY" == true ]] && echo ' (dirty)')"
