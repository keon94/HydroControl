# SPDX-License-Identifier: MIT
"""Deploy a root-owned copy of HydroControl for root to run.

Root's service used to run straight from the checkout, through
WorkingDirectory and PYTHONPATH. A checkout in someone's home is theirs to
change, so whatever could write to it chose what root ran at the next
restart (see hydroc/security/trust.py). `make install` now copies the tree
to INSTALL_ROOT, owned by root and writable by nobody else, and points the
unit, the user unit, the launcher and the shell plugins there.

What is copied: the files git tracks, when the source is a git checkout, so
untracked data -- probe dumps in tmp/, unpublished vendor files, a symlink
into someone's home -- never lands in a root-owned tree. An unpacked bundle has no git; it
is already only what make-bundle.sh chose, so every regular file in it is
copied. Symlinks are never copied: one in the deployed tree is a path root
would follow to wherever the link's owner pointed it.

Reading is done as carefully as writing. This runs as root over a tree its
owner can change while it runs, so the checkout is opened once, every
component without following a symlink, and everything after goes through
that one handle: the check that it is HydroControl, the owner, git, the
listing and every read. Swapping the checkout (or a directory above it) for
a symlink to /etc after that changes nothing this reads. Each file is opened
one component at a time with O_NOFOLLOW: a file swapped for a symlink to
/etc/shadow between listing and reading is refused, not copied world-readable
into /opt, and a file owned by anyone but the checkout's owner (root's,
hard-linked in) is refused too. git runs as the checkout's owner, not as
root, because a repository's own config can name commands for git to run,
and in the directory the handle holds (/proc/self/fd), not at a path.

The new copy is built beside the old one and swapped in by rename, so a
daemon starting mid-update finds either the old tree or the new one, never
half of each.
"""

from __future__ import annotations

import argparse
import errno
import glob
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time

from hydroc.security import trust

from .models import DeployReport, Skipped

INSTALL_ROOT = "/opt/hydrocontrol"

# Never part of a deployment, whatever the source.
_SKIP_DIRS = {".git", "__pycache__"}
_SKIP_SUFFIXES = (".pyc",)


# What marks a tree as HydroControl's, before root copies it anywhere.
_MARKS = ("Makefile", os.path.join("install", "install.py"),
          os.path.join("hydroc", "server", "main.py"))


class DeployError(Exception):
    """The deployment was refused or failed; nothing at the destination
    changed."""


# ── listing ─────────────────────────────────────────────────────────────────

def _as_owner(uid: int) -> dict:
    """subprocess arguments that run a command as `uid`, the checkout's
    owner, as read from the handle on it (never from its path, which can
    be pointed at a root-owned tree for that one stat and back again).

    Only when we are root and the owner is not: git in a user's repository
    reads that user's .git/config, which can name programs to run (an
    fsmonitor, a pager). Run as the user, that is the user running their
    own code.
    """
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C",
           "GIT_TERMINAL_PROMPT": "0"}
    if os.geteuid() != 0 or uid == 0:
        env["HOME"] = os.environ.get("HOME", "/")
        return {"env": env}
    import pwd
    try:
        pw = pwd.getpwuid(uid)
        home, gid = pw.pw_dir, pw.pw_gid
    except KeyError:
        home, gid = "/", uid
    env["HOME"] = home
    return {"env": env, "user": uid, "group": gid, "extra_groups": []}


def _git(src_fd: int, owner: int, *args: str) -> str:
    """git in the directory `src_fd` holds, as `owner`. The child changes
    into it through /proc/self/fd (before it drops to `owner`), so it is
    the directory opened and checked, wherever its path points now."""
    try:
        r = subprocess.run(("git", *args), cwd=f"/proc/self/fd/{src_fd}",
                           pass_fds=(src_fd,), capture_output=True,
                           text=True, timeout=60, **_as_owner(owner))
    except (OSError, subprocess.SubprocessError) as e:
        raise DeployError(f"git {args[0]} failed: {e}") from None
    if r.returncode != 0:
        raise DeployError(f"git {args[0]} failed: "
                          f"{(r.stderr or r.stdout).strip()}")
    return r.stdout


def is_git_checkout(src_fd: int) -> bool:
    # A worktree's .git is a file, a clone's a directory.
    try:
        os.stat(".git", dir_fd=src_fd, follow_symlinks=False)
        return True
    except FileNotFoundError:
        return False


def open_tree(path: str) -> int:
    """A handle on the directory `path`, opened from / one component at a
    time without following a symlink. `path` is already resolved
    (realpath), so a symlink met here is the tree changing under us."""
    if not os.path.isabs(path):
        raise DeployError(f"{path} is not an absolute path")
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        for p in [x for x in path.split("/") if x]:
            try:
                nfd = os.open(p, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
                              | os.O_CLOEXEC, dir_fd=fd)
            except OSError as e:
                if e.errno in (errno.ELOOP, errno.ENOTDIR):
                    raise DeployError(f"{path}: {p} is not a directory (a "
                                      "symlink?) -- refusing to read through it") from None
                raise DeployError(f"{path}: {e.strerror}") from None
            os.close(fd)
            fd = nfd
        return fd
    except BaseException:
        os.close(fd)
        raise


def manifest(src_fd: int, owner: int) -> list[str]:
    """Relative paths to deploy from the tree `src_fd` holds, sorted.

    A git checkout gives its tracked files. A checkout whose git cannot be
    asked is an error, not a reason to fall back to copying everything:
    everything is exactly what this is meant not to copy.
    """
    if is_git_checkout(src_fd):
        names = _git(src_fd, owner, "ls-files", "-z", "--cached").split("\0")
    else:
        names = []
        for d, dirs, files, _ in os.fwalk(".", dir_fd=src_fd):
            dirs[:] = sorted(x for x in dirs if x not in _SKIP_DIRS)
            rel = os.path.normpath(d)
            for f in files:
                names.append(f if rel == "." else os.path.join(rel, f))
    return sorted(n for n in names
                  if n and not n.endswith(_SKIP_SUFFIXES)
                  and not _SKIP_DIRS.intersection(n.split("/")[:-1]))


def stamp_from_git(src_fd: int, owner: int) -> dict:
    """What version.py reports, written down: /opt has no git to ask."""
    def one(*args: str) -> str:
        try:
            return _git(src_fd, owner, *args).strip()
        except DeployError:
            return ""
    return {"commit": one("rev-parse", "--short=12", "HEAD") or "unknown",
            "dirty": bool(one("status", "--porcelain", "--untracked-files=no")),
            "date": one("log", "-1", "--format=%cs"),
            "branch": one("rev-parse", "--abbrev-ref", "HEAD"),
            "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "source": "deployed"}


# ── reading safely ──────────────────────────────────────────────────────────

class _Skip(Exception):
    pass


def open_beneath(root_fd: int, rel: str) -> int:
    """Open `rel` under the directory `root_fd` without following a symlink.

    Raises _Skip for a path that is absent or is itself a symlink -- git
    tracks symlinks, and those are left out. Raises DeployError when a
    directory on the way is a symlink: git never lists a path through one,
    so that is the tree changing under us.
    """
    parts = rel.split("/")
    if any(p in ("", ".", "..") for p in parts):
        raise DeployError(f"refusing path {rel!r}")
    fd = os.dup(root_fd)
    try:
        for i, p in enumerate(parts[:-1]):
            try:
                nfd = os.open(p, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
                              | os.O_CLOEXEC, dir_fd=fd)
            except FileNotFoundError:
                raise _Skip("missing") from None
            except OSError as e:
                if e.errno in (errno.ELOOP, errno.ENOTDIR):
                    raise DeployError(
                        f"{'/'.join(parts[:i + 1])} is not a directory "
                        f"(a symlink?) -- refusing to read through it") from None
                raise
            os.close(fd)
            fd = nfd
        try:
            return os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW
                           | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=fd)
        except FileNotFoundError:
            raise _Skip("missing") from None
        except OSError as e:
            if e.errno == errno.ELOOP:
                raise _Skip("symlink") from None
            raise
    finally:
        os.close(fd)


# ── writing ─────────────────────────────────────────────────────────────────

def _own(path_or_fd, root: bool) -> None:
    if not root:
        return
    if isinstance(path_or_fd, int):
        os.fchown(path_or_fd, 0, 0)
    else:
        os.chown(path_or_fd, 0, 0, follow_symlinks=False)


def _mkdirs(top: str, rel: str, root: bool, made: set[str]) -> None:
    path = top
    for p in rel.split("/") if rel else []:
        path = os.path.join(path, p)
        if path in made:
            continue
        os.mkdir(path, 0o700)
        os.chmod(path, 0o755)
        _own(path, root)
        made.add(path)


def _copy_one(src_fd: int, rel: str, stage: str, src_owner: int, root: bool,
              made: set[str]) -> None:
    fd = open_beneath(src_fd, rel)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise _Skip("not a regular file")
        # A checkout's files are its owner's. One that isn't -- root's,
        # hard-linked in, say -- is a way to have root read it into /opt.
        if st.st_uid != src_owner:
            raise DeployError(f"{rel} is owned by uid {st.st_uid}, not the "
                              f"checkout's owner ({src_owner}) -- refusing to copy it")
        _mkdirs(stage, os.path.dirname(rel), root, made)
        mode = 0o755 if st.st_mode & stat.S_IXUSR else 0o644
        out = os.open(os.path.join(stage, rel),
                      os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
                      | os.O_CLOEXEC, 0o600)
        try:
            with os.fdopen(os.dup(fd), "rb") as r, \
                    os.fdopen(os.dup(out), "wb") as w:
                shutil.copyfileobj(r, w)
            os.fchmod(out, mode)
            _own(out, root)
        finally:
            os.close(out)
    finally:
        os.close(fd)


def _clear_leftovers(parent: str, name: str) -> None:
    """Stage and backup trees from an install that died half way."""
    for old in glob.glob(os.path.join(parent, f".{name}.new-*")) + \
            glob.glob(os.path.join(parent, f".{name}.old-*")):
        if os.path.isdir(old) and not os.path.islink(old):
            shutil.rmtree(old, ignore_errors=True)


def deploy(src: str, dest: str = INSTALL_ROOT, *,
           root: bool | None = None) -> DeployReport:
    """Copy `src` to `dest` as described in the module docstring.

    `root` (default: whether we are root) makes the copy root's and insists
    that `dest`'s parent is root's alone; without it the copy belongs to
    whoever runs this, which is what the tests use.
    """
    if root is None:
        root = os.geteuid() == 0
    src = os.path.realpath(src)
    dest = os.path.abspath(dest)
    if os.path.realpath(dest) == src:
        raise DeployError(f"{src} is already the deployed copy")
    src_fd = open_tree(src)
    try:
        return _deploy(src, src_fd, dest, root)
    finally:
        os.close(src_fd)


def _is_ours(src_fd: int) -> bool:
    for m in _MARKS:
        try:
            fd = open_beneath(src_fd, m)
        except _Skip:
            return False
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                return False
        finally:
            os.close(fd)
    return True


def _deploy(src: str, src_fd: int, dest: str, root: bool) -> DeployReport:
    """deploy(), through the one handle on the checkout."""
    parent, name = os.path.split(dest)
    if not _is_ours(src_fd):
        raise DeployError(f"{src} does not look like HydroControl")
    if os.path.lexists(dest) and (os.path.islink(dest)
                                  or not os.path.isdir(dest)):
        raise DeployError(f"{dest} exists and is not a directory -- "
                          f"refusing to replace it")
    if root:
        os.makedirs(parent, 0o755, exist_ok=True)
        if not trust.root_only(parent):
            raise DeployError(f"{parent} can be changed by someone other than "
                              f"root, so a copy there would not be root's alone")

    src_owner = os.fstat(src_fd).st_uid
    names = manifest(src_fd, src_owner)
    if not names:
        raise DeployError(f"nothing to deploy from {src}")
    report = DeployReport(dest=dest)

    _clear_leftovers(parent, name)
    stage = tempfile.mkdtemp(prefix=f".{name}.new-", dir=parent)
    try:
        _own(stage, root)
        made: set[str] = set()
        for rel in names:
            try:
                _copy_one(src_fd, rel, stage, src_owner, root, made)
                report.copied += 1
            except _Skip as why:
                report.skipped.append(Skipped(rel, str(why)))

        if is_git_checkout(src_fd):
            report.stamp = stamp_from_git(src_fd, src_owner)
            path = os.path.join(stage, "build.json")
            with open(path, "x", encoding="utf-8") as fh:
                json.dump(report.stamp, fh, indent=2)
                fh.write("\n")
            os.chmod(path, 0o644)
            _own(path, root)
        os.chmod(stage, 0o755)

        old = None
        if os.path.lexists(dest):
            old = f"{parent}/.{name}.old-{os.getpid()}-{time.monotonic_ns()}"
            os.rename(dest, old)
        try:
            os.rename(stage, dest)
        except OSError:
            if old:
                os.rename(old, dest)
            raise
        if old:
            shutil.rmtree(old, ignore_errors=True)
    except BaseException:
        if os.path.isdir(stage):
            shutil.rmtree(stage, ignore_errors=True)
        raise

    if root and not (trust.root_only(dest) and trust.tree_root_only(dest)):
        raise DeployError(f"{dest} was deployed but is not root's alone -- "
                          f"check its ownership and modes")
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m install.deploy",
                                 description=__doc__.splitlines()[0])
    ap.add_argument("src", help="the checkout or unpacked bundle")
    ap.add_argument("dest", nargs="?", default=INSTALL_ROOT)
    a = ap.parse_args(argv)
    try:
        r = deploy(a.src, a.dest)
    except (DeployError, OSError) as e:
        print(f"deploy failed: {e}", file=sys.stderr)
        return 1
    build = ""
    if r.stamp:
        build = f", build {r.stamp['commit']}" + \
            (" (dirty)" if r.stamp["dirty"] else "")
    print(f"deployed {r.copied} files to {r.dest}{build}")
    for s in r.skipped:
        print(f"skipped {s.path} ({s.why})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
