# SPDX-License-Identifier: MIT
"""
python -m api.generate — the daemon's API clients, from its schema.

    make clients                 (runs this as you, never as root)

Builds the OpenAPI document from the server's routers
(hydroc.server.schema) and generates a client from it beside the code that
uses it, so no tree mixes Python and TypeScript:

    web/client/src/                   TypeScript fetch client, for the page
                                      (@hey-api/openapi-ts, web/client/package.json)
    desktop/client/hydroc_client/     Python client, for the window and the tray
                                      (openapi-python-client, the uv group
                                      `clients` in pyproject.toml)

Both generators are pinned, by web/client/package-lock.json and uv.lock, so the
same schema gives the same files. openapi.json is written last, once both
clients are: it says what the clients were made from, and the suite fails
when it no longer matches the routes (tests/ui/test_clients.py). When it
matches already, nothing runs and no generator is needed, so an install
from a tree whose clients are current needs neither node nor npm.

Never as root: the generators come from npm and PyPI, and root runs
nothing it didn't get from the system or this tree (install/deploy.py).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

from hydroc.server.schema import build_schema

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCHEMA = os.path.join(HERE, "openapi.json")
TS_DIR = os.path.join(ROOT, "web", "client")
TS_OUT = "src"
PY_DIR = os.path.join(ROOT, "desktop", "client")
PY_PACKAGE = "hydroc_client"


class GenerateError(SystemExit):
    """A generator couldn't run or failed; the clients were left as they were."""


def schema_text() -> str:
    """The schema as it is written to openapi.json."""
    return json.dumps(build_schema(), indent=2, ensure_ascii=False) + "\n"


def current(text: str) -> bool:
    """Whether the clients on disk were made from this schema."""
    try:
        with open(SCHEMA, encoding="utf-8") as fh:
            on_disk = fh.read()
    except OSError:
        return False
    return on_disk == text and all(os.path.isdir(p) for p in (
        os.path.join(TS_DIR, TS_OUT), os.path.join(PY_DIR, PY_PACKAGE)))


def _run(cmd: list[str], cwd: str) -> None:
    try:
        subprocess.run(cmd, cwd=cwd, check=True)
    except FileNotFoundError as e:
        raise GenerateError(f"{cmd[0]} isn't installed: {e}") from e
    except subprocess.CalledProcessError as e:
        raise GenerateError(f"{' '.join(cmd)} failed ({e.returncode})") from e


def _generate_ts(schema: str) -> None:
    """The TypeScript client, with the generator its lockfile names."""
    npm = shutil.which("npm") or "npm"
    _run([npm, "ci", "--silent", "--no-audit", "--no-fund"], TS_DIR)
    _run([os.path.join(TS_DIR, "node_modules", ".bin", "openapi-ts"),
          "-i", schema, "-o", TS_OUT], TS_DIR)


def _generate_py(schema: str) -> None:
    """The Python client, with the generator in this environment (uv's
    `clients` group)."""
    tool = os.path.join(os.path.dirname(sys.executable), "openapi-python-client")
    if not os.path.exists(tool):
        raise GenerateError("openapi-python-client isn't in this environment: "
                            "run with `uv run --group clients`")
    _run([tool, "generate", "--path", schema, "--meta", "none", "--overwrite",
          "--config", os.path.join(PY_DIR, "config.yaml"),
          "--output-path", os.path.join(PY_DIR, PY_PACKAGE)], PY_DIR)


def generate(*, force: bool = False) -> bool:
    """Make the clients if the schema changed (or `force`). True if they
    were made, False if they were current."""
    text = schema_text()
    if not force and current(text):
        return False
    with tempfile.TemporaryDirectory(prefix="hydroc-schema-") as tmp:
        path = os.path.join(tmp, "openapi.json")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        _generate_ts(path)
        _generate_py(path)
    with open(SCHEMA, "w", encoding="utf-8") as fh:
        fh.write(text)
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="make clients", description=__doc__.split("\n")[1])
    parser.add_argument("--force", action="store_true",
                        help="make them even if the schema is unchanged (a new generator)")
    args = parser.parse_args(argv)
    if os.geteuid() == 0:
        raise GenerateError("the clients are made as you, not root: run `make clients` "
                            "without sudo")
    made = generate(force=args.force)
    print("clients: generated from the new schema" if made else "clients: current")
    return 0


if __name__ == "__main__":
    sys.exit(main())
