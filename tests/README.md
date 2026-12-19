# Tests

    uv run python -m unittest discover -s tests -t .

`-t .` matters: the tests import each other and `tests` as a package. Make
the environment once with `uv venv --system-site-packages`, or the desktop
window's tests skip: they need the system's PyGObject, which isn't on PyPI.
Plain `python3 -m unittest ...` works too, where the distribution's PyYAML
and jsonschema are installed.

| Folder | What goes there |
|---|---|
| `machines/` | Anything that knows a machine: registers, firmware, identification, EC and UEFI writes, per-model behaviour. `fake_machine.py` fakes a described machine at the operating system; `test_<variant>_recorded.py` pins what that variant gets written. |
| `engine/` | The daemon and its logic, with no knowledge of any machine: the API, tokens, power and battery handling, sysfs readers, settings. |
| `ui/` | The interfaces: the page (`web/`), the desktop window and the tray (`desktop/`), the API clients (`api/`). |
| `tools/` | The root-level probe and capture scripts. |
| `install/` | The installer, CI, and what the installer tells people to run. |

Files that read the repository use `REPO_ROOT` from `tests/__init__.py`, so
moving a test between folders never changes its paths. `tests/__init__.py`
also pins the machine unidentified for the whole suite, so it never reads
or writes the machine it runs on: tests about a machine pin a stub
(`engine/stub_machine.py`) or fake one whole (`machines/fake_machine.py`).
