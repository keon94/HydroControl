# Tests

    uv run python -m unittest discover -s tests -t .

`-t .` matters: the tests import each other and `tests` as a package. Make
the environment once with `uv venv --system-site-packages`, or the desktop
window's tests skip: they need the system's PyGObject, which isn't on PyPI.
Plain `python3 -m unittest ...` works too, where the distribution's PyYAML
and jsonschema are installed.

| Folder | What goes there |
|---|---|
| `machines/` | Anything that knows a machine: registers, firmware, identification, EC and UEFI writes, per-model behaviour. `fake_machine.py` fakes a G2 at the operating system; `test_g2_recorded.py` pins what the G2 gets written. |
| `engine/` | The daemon and its logic, with no knowledge of any machine: the API, tokens, power and battery handling, sysfs readers, settings. |
| `ui/` | The interfaces: the page (`web/`), the desktop window and the tray (`desktop/`), the API clients (`api/`). |
| `tools/` | The root-level probe and capture scripts. |
| `install/` | The installer, CI, and what the installer tells people to run. |

Files that read the repository use `REPO_ROOT` from `tests/__init__.py`, so
moving a test between folders never changes its paths. `tests/__init__.py`
also pins the G1 for the whole suite, until the vendors/ migration
(docs/declarative-vendors.md) replaces that.
