# SPDX-License-Identifier: MIT
"""Load the machine data in config/, check it, and identify the machine.

    config/schema/core.yaml                   the core level
    config/schema/chassis/<chassis>.yaml      a chassis level
    config/schema/brands/<brand>.yaml         a brand level
    config/chassis/<chassis>.yaml             facts shared by a chassis
    config/brands/<brand>/<family>.yaml       one family of machines

A family file is checked against its three levels at once, with unknown
fields rejected, and then against the rules a schema can't express (below).
Anything wrong makes `load()` raise ConfigError with every problem found, and
the caller treats the machine as unidentified: read-only, nothing written.

What this module does not do: know what any section past the core means.
The chassis packages in vendors/chassis/ interpret their own sections: each
has `check(variant, where)` for its rules past the schema, and
`read_match(chassis)` for what the hardware says about `match.chassis`.
`identify()` takes the DMI strings and that reader as arguments, so it can
be tested without hardware; `detect()` (at the end) wires in the real ones
and builds the machine's class.

The rules past the schema:

- Mapping keys are strings, and never repeat. PyYAML turns `0x10:` into the
  integer 16, which JSON Schema skips without checking, and keeps the last of
  two equal keys without a word.
- A file sits at the path its brand and family name: brands/<brand>/<family>.
- A register's fields fit in it and don't overlap; `width` comes with
  `endian`; a table (`length`) has no fields; no two registers share a byte.
- A value selects or reads as one mode only; `mode_cycle` lists modes.
- Patches: only for a variant with `base_firmware`; every key already in the
  variant; no firmware in two patches, twice in one, or equal to the base;
  and the variant with each patch applied passes every check above.
- Whatever the chassis package's `check()` adds.
- A machine file in patches/brands/<brand>/<family>-<variant>.h names a
  variant whose chassis declares a driver, and passes that chassis's
  `driver.problems()`: known flags, a DMI match the driver binds the
  variant with, and no rw register the driver writes.
"""

from __future__ import annotations

import copy
import importlib
import os
import pkgutil
import re
from dataclasses import dataclass, field
from typing import Callable, Mapping

CONFIG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "config")

DRAFT = "https://json-schema.org/draft/2020-12/schema"
CORE_ID = "urn:hydrocontrol:schema:core"
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")


class ConfigError(Exception):
    """The config can't be used. `problems` lists each one, file first."""

    def __init__(self, problems: list[str]):
        self.problems = list(problems)
        super().__init__("\n".join(self.problems))


def slug(name: str) -> str:
    """"HYDROC-16" -> "hydroc-16", "Eluktronics" -> "eluktronics"."""
    return re.sub(r"\s+", "-", name.strip().lower())


# -- YAML ----------------------------------------------------------------------

def _yaml():
    try:
        import yaml
    except ImportError as e:                     # the daemon must still start
        raise ConfigError([f"PyYAML is not installed ({e})"]) from e
    return yaml


def _strict_loader():
    yaml = _yaml()

    class StrictLoader(yaml.SafeLoader):
        """Refuses duplicate keys and keys that aren't strings."""

    def construct_mapping(loader, node, deep=False):
        loader.flatten_mapping(node)
        out = {}
        for key_node, value_node in node.value:
            key = loader.construct_object(key_node, deep=deep)
            mark = key_node.start_mark
            if not isinstance(key, str):
                raise yaml.constructor.ConstructorError(
                    None, None,
                    f"key {key_node.value!r} reads as {type(key).__name__} "
                    f"{key!r}, not a name; numbers are values, never keys", mark)
            if key in out:
                raise yaml.constructor.ConstructorError(
                    None, None, f"duplicate key {key!r}", mark)
            out[key] = loader.construct_object(value_node, deep=deep)
        return out

    StrictLoader.add_constructor(
        yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, construct_mapping)
    return StrictLoader


def load_yaml(path: str):
    """One YAML file, refusing duplicate and non-string keys."""
    yaml = _yaml()
    try:
        with open(path, encoding="utf-8") as fh:
            return yaml.load(fh, Loader=_strict_loader())   # noqa: S506 -- SafeLoader subclass
    except yaml.MarkedYAMLError as e:
        mark = e.problem_mark
        at = f", line {mark.line + 1}" if mark is not None else ""
        raise ConfigError([f"{path}{at}: {e.problem}"]) from e
    except yaml.YAMLError as e:
        raise ConfigError([f"{path}: {e}"]) from e
    except OSError as e:
        raise ConfigError([f"{path}: {e.strerror}"]) from e


# -- schemas -------------------------------------------------------------------

@dataclass
class _Schemas:
    """The schema documents, by level, and a validator factory over all of them."""
    core: dict
    chassis: dict[str, dict]                     # name -> schema document
    brands: dict[str, dict]                      # slug -> schema document
    _registry: object = None

    def validator(self, schema: dict):
        from jsonschema import Draft202012Validator
        return Draft202012Validator(schema, registry=self._registry)


def _jsonschema():
    try:
        from jsonschema import Draft202012Validator   # noqa: F401 -- 4.0
        import referencing                            # noqa: F401 -- 4.18
    except ImportError as e:
        raise ConfigError([f"jsonschema 4.18 or later is not installed ({e})"]) from e


def load_schemas(config_dir: str = CONFIG_DIR) -> _Schemas:
    _jsonschema()
    from jsonschema import Draft202012Validator
    from jsonschema.exceptions import SchemaError
    from referencing import Registry, Resource

    problems = []
    sdir = os.path.join(config_dir, "schema")

    def read(path, want_id):
        doc = load_yaml(path)
        rel = os.path.relpath(path, config_dir)
        if not isinstance(doc, dict):
            problems.append(f"{rel}: not a schema")
            return None
        if doc.get("$schema") != DRAFT:
            problems.append(f"{rel}: $schema must be {DRAFT}")
        if doc.get("$id") != want_id:
            problems.append(f"{rel}: $id must be {want_id}, not {doc.get('$id')!r}")
        try:
            Draft202012Validator.check_schema(doc)
        except SchemaError as e:
            problems.append(f"{rel}: not valid JSON Schema: {e.message}")
        return doc

    core = read(os.path.join(sdir, "core.yaml"), CORE_ID)
    chassis = {}
    for name, path in _yaml_files(os.path.join(sdir, "chassis")):
        chassis[name] = read(path, f"urn:hydrocontrol:schema:chassis:{name}")
    brands = {}
    for name, path in _yaml_files(os.path.join(sdir, "brands")):
        brands[name] = read(path, f"urn:hydrocontrol:schema:brand:{name}")
    if problems:
        raise ConfigError(problems)

    docs = [core, *chassis.values(), *brands.values()]
    registry = Registry().with_resources(
        (d["$id"], Resource.from_contents(d)) for d in docs)
    return _Schemas(core=core, chassis=chassis, brands=brands, _registry=registry)


def _yaml_files(directory: str) -> list[tuple[str, str]]:
    """(name without .yaml, path) for each YAML file directly in a directory."""
    try:
        names = sorted(os.listdir(directory))
    except FileNotFoundError:
        return []
    return [(n[:-5], os.path.join(directory, n)) for n in names
            if n.endswith(".yaml") and os.path.isfile(os.path.join(directory, n))]


def _combined(*refs: str) -> dict:
    """The schemas at `refs` applied together, with anything none of them
    names rejected. unevaluatedProperties, not additionalProperties: the
    latter makes each part reject the others' fields."""
    return {"$schema": DRAFT, "allOf": [{"$ref": r} for r in refs],
            "unevaluatedProperties": False}


def _schema_problems(validator, instance, where: str) -> list[str]:
    """The error that says what is actually wrong.

    When a nested part fails, the combined schema also reports every field
    that part names as unevaluated, and best_match ranks that noise first.
    So an unevaluated-properties error is reported only when it is the only
    kind: then it is a field no level defines.
    """
    from jsonschema.exceptions import best_match
    errors = list(validator.iter_errors(instance))
    if not errors:
        return []
    real = [e for e in errors if e.validator != "unevaluatedProperties"]
    err = best_match(real or errors)
    path = "/".join(str(p) for p in err.absolute_path)
    return [f"{where}{'/' + path if path else ''}: {err.message}"]


# -- the data ------------------------------------------------------------------

@dataclass(frozen=True)
class Variant:
    """One variant as written, with where it came from."""
    key: str                                     # <brand>/<family>/<variant>
    path: str                                    # its file, relative to config/
    brand: str
    family: str
    chassis: str
    data: dict = field(repr=False)               # the variant as written, patches included
    driver_file: str | None = None               # its file in patches/brands/, absolute
    driver_flags: frozenset | None = None        # the flags that file claims

    @property
    def name(self) -> str:
        return self.data["name"]

    @property
    def base_firmware(self) -> dict | None:
        return self.data.get("base_firmware")

    @property
    def refused(self) -> str | None:
        """Why nothing may be written to this variant, or None."""
        if self.base_firmware is None:
            return (f"{self.name} has no base_firmware in {self.path}: its data "
                    f"has not been verified on any firmware, so it is shown "
                    f"and read but never written to")
        return None


@dataclass(frozen=True)
class Config:
    variants: dict[str, Variant]                 # by key
    chassis: dict[str, dict]                     # chassis files, by name
    patches_dir: str = ""                        # patches/, beside config/


def patches_dir_for(config_dir: str) -> str:
    """patches/ sits beside config/, in the checkout and in the bundle."""
    return os.path.join(os.path.dirname(os.path.abspath(config_dir)), "patches")


def load(config_dir: str = CONFIG_DIR) -> Config:
    """Everything under config/, and the machine files in patches/brands/,
    checked. Raises ConfigError listing every problem found."""
    schemas = load_schemas(config_dir)
    problems: list[str] = []

    chassis_files = {}
    cdir = os.path.join(config_dir, "chassis")
    for name, path in _yaml_files(cdir):
        rel = os.path.relpath(path, config_dir)
        if name not in schemas.chassis:
            problems.append(f"{rel}: no schema config/schema/chassis/{name}.yaml")
            continue
        try:
            doc = load_yaml(path)
        except ConfigError as e:
            problems += e.problems
            continue
        v = schemas.validator({"$ref": f"urn:hydrocontrol:schema:chassis:{name}#/$defs/chassis"})
        found = _schema_problems(v, doc, rel)
        problems += found
        if not found:
            chassis_files[name] = doc

    variants: dict[str, Variant] = {}
    bdir = os.path.join(config_dir, "brands")
    for stray, path in _yaml_files(bdir):
        problems.append(f"{os.path.relpath(path, config_dir)}: a family file "
                        f"belongs in brands/<brand>/<family>.yaml")
    for brand_dir in sorted(os.listdir(bdir)) if os.path.isdir(bdir) else []:
        if not os.path.isdir(os.path.join(bdir, brand_dir)):
            continue
        for fam, path in _yaml_files(os.path.join(bdir, brand_dir)):
            try:
                found = _load_family(schemas, chassis_files, config_dir, path,
                                     brand_dir, fam)
            except ConfigError as e:
                problems += e.problems
                continue
            for v in found:
                variants[v.key] = v

    pdir = patches_dir_for(config_dir)
    if not problems:
        variants, found = _driver_files(variants, chassis_files, pdir)
        problems += found
    if problems:
        raise ConfigError(problems)
    return Config(variants=variants, chassis=chassis_files, patches_dir=pdir)


def _load_family(schemas, chassis_files, config_dir, path, brand_dir, fam) -> list[Variant]:
    rel = os.path.relpath(path, config_dir)
    doc = load_yaml(path)
    if not isinstance(doc, dict):
        raise ConfigError([f"{rel}: not a mapping"])

    # The levels this file is checked against, named by the file itself.
    problems = []
    brand, family, chassis = doc.get("brand"), doc.get("family"), doc.get("chassis")
    if isinstance(brand, str) and slug(brand) != brand_dir:
        problems.append(f"{rel}: brand {brand!r} belongs in brands/{slug(brand)}/")
    if isinstance(family, str) and slug(family) != fam:
        problems.append(f"{rel}: family {family!r} belongs in {slug(family)}.yaml")
    if brand_dir not in schemas.brands:
        problems.append(f"{rel}: no schema config/schema/brands/{brand_dir}.yaml")
    if isinstance(chassis, str) and chassis not in schemas.chassis:
        problems.append(f"{rel}: no schema config/schema/chassis/{chassis}.yaml")
    elif isinstance(chassis, str) and chassis not in chassis_files:
        problems.append(f"{rel}: no usable config/chassis/{chassis}.yaml")
    if problems:
        raise ConfigError(problems)

    levels = [CORE_ID, f"urn:hydrocontrol:schema:chassis:{chassis}",
              f"urn:hydrocontrol:schema:brand:{brand_dir}"]
    problems += _schema_problems(schemas.validator(_combined(*levels)), doc, rel)
    if problems:                    # brand, family, chassis may not be strings
        raise ConfigError(problems)

    variant_schema = schemas.validator(_combined(*(f"{lv}#/$defs/variant" for lv in levels)))
    out = []
    for key, data in doc["variants"].items():
        where = f"{rel}: variants/{key}"
        found = _schema_problems(variant_schema, data, where)
        if not found:
            found = _variant_problems(data, where, chassis)
        if not found:
            found = _patch_problems(data, where, variant_schema, chassis)
        if found:
            problems += found
            continue
        out.append(Variant(key=f"{slug(brand)}/{slug(family)}/{key}", path=rel,
                           brand=brand, family=family, chassis=chassis, data=data))
    if problems:
        raise ConfigError(problems)
    return out


# -- the machine files in patches/ ---------------------------------------------

def driver_file_name(key: str) -> tuple[str, str]:
    """patches/brands/<brand>/<family>-<variant>.h, as (brand, file name)."""
    brand, family, variant = key.split("/")
    return brand, f"{family}-{variant}.h"


def _driver_files(variants: dict[str, Variant], chassis_files: dict,
                  pdir: str) -> tuple[dict[str, Variant], list[str]]:
    """Find each variant's machine file, and have its chassis check it.

    A variant without one relies on the stock driver. A file is a problem
    when it names no variant, its chassis declares no driver, or its
    chassis package finds fault with it."""
    problems = []
    out = dict(variants)
    expected = {}
    for key, v in variants.items():
        brand, name = driver_file_name(key)
        expected[(brand, name)] = key
    bdir = os.path.join(pdir, "brands")
    for brand in sorted(os.listdir(bdir)) if os.path.isdir(bdir) else []:
        for name in sorted(os.listdir(os.path.join(bdir, brand))):
            path = os.path.join(bdir, brand, name)
            rel = os.path.relpath(path, os.path.dirname(pdir))
            key = expected.get((brand, name))
            if key is None:
                problems.append(f"{rel}: names no variant in config/ "
                                f"(patches/brands/<brand>/<family>-<variant>.h)")
                continue
            v = variants[key]
            driver = chassis_files[v.chassis].get("driver")
            if driver is None:
                problems.append(f"{rel}: chassis {v.chassis!r} declares no driver")
                continue
            pkg = importlib.import_module(f"vendors.chassis.{v.chassis}.driver")
            try:
                with open(path, encoding="utf-8") as fh:
                    machine = pkg.parse(fh.read())
            except (OSError, UnicodeDecodeError, ValueError) as e:
                problems.append(f"{rel}: {e}")
                continue
            sets = [("", v.data.get("registers", {}))]
            for i, patch in enumerate(v.data.get("patches", [])):
                body = {k: val for k, val in patch.items() if k not in PATCH_ONLY}
                sets.append((f"patches/{i} applied: ",
                             merge(v.data, body).get("registers", {})))
            problems += pkg.problems(machine, driver, v.data, sets, rel)
            out[key] = Variant(v.key, v.path, v.brand, v.family, v.chassis, v.data,
                               driver_file=path, driver_flags=machine.flags)
    return out, problems


# -- the rules past the schema -------------------------------------------------

def _variant_problems(v: dict, where: str, chassis: str) -> list[str]:
    return _register_problems(v.get("registers", {}), where) + \
        _mode_problems(v, where) + _chassis_problems(chassis, v, where)


def _chassis_problems(chassis: str, v: dict, where: str) -> list[str]:
    """The chassis package's own rules, if it has a package."""
    try:
        pkg = importlib.import_module(f"vendors.chassis.{chassis}")
    except ModuleNotFoundError as e:
        if e.name != f"vendors.chassis.{chassis}":
            raise
        return []
    check = getattr(pkg, "check", None)
    return check(v, where) if check else []


def _register_problems(registers: dict, where: str) -> list[str]:
    problems = []
    spans = []                                   # (first byte, last byte + 1, name)
    for name, reg in registers.items():
        at = f"{where}/registers/{name}"
        length, width = reg.get("length"), reg.get("width")
        if length is not None and width is not None:
            problems.append(f"{at}: length (a table) and width (one long value) exclude each other")
        if (width is None) != (reg.get("endian") is None):
            problems.append(f"{at}: width and endian go together")
        if length is not None and "fields" in reg:
            problems.append(f"{at}: a table (length) has no fields")
        bits = 8 * (width or 1)
        taken = 0
        for fname, f in reg.get("fields", {}).items():
            mask = ((1 << f.get("width", 1)) - 1) << f["bit"]
            if f["bit"] + f.get("width", 1) > bits:
                problems.append(f"{at}/fields/{fname}: bits {f['bit']}.."
                                f"{f['bit'] + f.get('width', 1) - 1} don't fit in {bits} bits")
            elif mask & taken:
                problems.append(f"{at}/fields/{fname}: overlaps another field")
            taken |= mask
        spans.append((reg["addr"], reg["addr"] + (length or width or 1), name))
    spans.sort()
    for (a0, a1, an), (b0, _b1, bn) in zip(spans, spans[1:]):
        if b0 < a1:
            problems.append(f"{where}/registers: {an} and {bn} share address 0x{b0:04X}")
    return problems


def _mode_problems(v: dict, where: str) -> list[str]:
    problems = []
    modes = v.get("modes", {})
    owner: dict[int, str] = {}
    for name, m in modes.items():
        for value in [m["value"], *m.get("reads", [])]:
            if value in owner and owner[value] != name:
                problems.append(f"{where}/modes/{name}: 0x{value:02X} already "
                                f"reads as {owner[value]}")
            owner.setdefault(value, name)
    cycle = v.get("mode_cycle")
    if cycle is not None:
        if not modes:
            problems.append(f"{where}/mode_cycle: there are no modes")
        for m in cycle:
            if modes and m not in modes:
                problems.append(f"{where}/mode_cycle: {m!r} is not one of modes")
    return problems


def _key(fw: dict) -> tuple[str, str]:
    return fw["ec"], fw["bios"]


def _show(fw: dict) -> str:
    return f"EC {fw['ec']} / BIOS {fw['bios']}"


PATCH_ONLY = ("firmwares", "description")


def _patch_problems(v: dict, where: str, variant_schema, chassis: str) -> list[str]:
    patches = v.get("patches")
    if not patches:
        return []
    base = v.get("base_firmware")
    if base is None:
        return [f"{where}/patches: patches need a base_firmware to differ from"]
    problems = []
    seen: dict[tuple, int] = {}
    for i, patch in enumerate(patches):
        at = f"{where}/patches/{i}"
        for fw in patch["firmwares"]:
            k = _key(fw)
            if k == _key(base):
                problems.append(f"{at}: {_show(fw)} is the base_firmware")
            elif k in seen:
                other = "this patch" if seen[k] == i else f"patch {seen[k]}"
                problems.append(f"{at}: {_show(fw)} is already in {other}")
            seen.setdefault(k, i)
        body = {k: val for k, val in patch.items() if k not in PATCH_ONLY}
        problems += _not_in_base(body, v, at)
        if problems:
            continue
        merged = merge(v, body)
        found = _schema_problems(variant_schema, merged, f"{at} applied")
        problems += found or _variant_problems(merged, f"{at} applied", chassis)
    return problems


def _not_in_base(patch: dict, base: dict, at: str) -> list[str]:
    """A patch changes the variant; it never adds to it."""
    problems = []
    for k, val in patch.items():
        if k not in base:
            problems.append(f"{at}/{k}: not in the variant; a patch can only change what is there")
        elif isinstance(val, dict) and isinstance(base[k], dict):
            problems += _not_in_base(val, base[k], f"{at}/{k}")
        elif isinstance(val, dict) != isinstance(base[k], dict):
            problems.append(f"{at}/{k}: a map in one and not the other")
    return problems


def merge(base: dict, patch: dict) -> dict:
    """`base` with `patch` on top: maps merge one key at a time, anything
    else (lists included) is replaced whole. Neither argument is changed."""
    out = copy.deepcopy(base)
    for k, val in patch.items():
        if isinstance(val, dict) and isinstance(out.get(k), dict):
            out[k] = merge(out[k], val)
        else:
            out[k] = copy.deepcopy(val)
    return out


# -- firmware ------------------------------------------------------------------

@dataclass(frozen=True)
class Resolved:
    """A variant's data for the firmware running now."""
    variant: Variant
    data: dict = field(repr=False)               # base, with the matching patch applied
    status: str                                  # "base", "patch" or "unverified"
    running: dict | None                         # {ec, bios}, or None if unreadable

    @property
    def note(self) -> str | None:
        """What to tell people about the firmware, or None when it was measured."""
        if self.status != "unverified":
            return None
        base = _show(self.variant.base_firmware)
        now = _show(self.running) if self.running else "unreadable firmware versions"
        return (f"This firmware ({now}) has not been verified with this "
                f"app; its data was measured on {base}.")


def resolve(variant: Variant, running: dict | None) -> Resolved:
    """The data to use on `running` firmware ({ec, bios} strings).

    Exact matches only: the base data on base_firmware, the base with a
    patch on a firmware that patch lists, and the base, marked unverified,
    on anything else. The class's own checks on the hardware still catch
    firmware that doesn't respond as measured.
    """
    base = {k: val for k, val in variant.data.items() if k != "patches"}
    if variant.base_firmware is None:
        raise ValueError(variant.refused)
    if running is not None and _key(running) == _key(variant.base_firmware):
        return Resolved(variant, base, "base", running)
    for patch in variant.data.get("patches", []):
        if running is not None and any(_key(fw) == _key(running) for fw in patch["firmwares"]):
            body = {k: val for k, val in patch.items() if k not in PATCH_ONLY}
            return Resolved(variant, merge(base, body), "patch", running)
    return Resolved(variant, base, "unverified", running)


def firmware_from_dmi(dmi: Mapping[str, str]) -> dict | None:
    """The running {ec, bios} from DMI fields, or None if either is missing."""
    ec, bios = dmi.get("ec_firmware_release", "").strip(), dmi.get("bios_version", "").strip()
    return {"ec": ec, "bios": bios} if ec and bios else None


# -- identification ------------------------------------------------------------

@dataclass(frozen=True)
class Identity:
    """Which variant this machine is, or why none."""
    variant: Variant | None
    why: str                                     # how it was decided, for people


def identify(config: Config, dmi: Mapping[str, str],
             read_chassis: Callable[[str], Mapping[str, object] | None]) -> Identity:
    """Exactly one variant whose DMI strings and chassis readings all match.

    `dmi` maps DMI field names to their contents. `read_chassis(name)` returns
    what that chassis's transport reads for `match.chassis` (on Uniwill,
    {"project_id": ...}), or None if it can't be read. It is called only for
    chassis with a DMI candidate, once each. A chassis that can't be read
    matches nothing: DMI strings alone can be blanked by a firmware flash.
    """
    def dmi_ok(v):
        return all(dmi.get(f, "").strip() in accepted
                   for f, accepted in v.data["match"]["dmi"].items())

    candidates = [v for v in config.variants.values() if dmi_ok(v)]
    if not candidates:
        return Identity(None, "no variant's DMI strings match this machine")

    readings: dict[str, Mapping | None] = {}
    for v in candidates:
        if v.chassis not in readings:
            try:
                readings[v.chassis] = read_chassis(v.chassis)
            except Exception:                    # noqa: BLE001 -- unreadable is "no"
                readings[v.chassis] = None

    def chassis_ok(v):
        got = readings[v.chassis]
        want = v.data["match"].get("chassis", {})
        return got is not None and all(got.get(k) == val for k, val in want.items())

    matched = [v for v in candidates if chassis_ok(v)]
    names = ", ".join(v.name for v in candidates)
    if len(matched) == 1:
        return Identity(matched[0], f"DMI and {matched[0].chassis} chassis readings")
    if not matched:
        unread = sorted(c for c, r in readings.items() if r is None)
        if unread:
            return Identity(None, f"DMI says {names}, but the {', '.join(unread)} "
                                  f"chassis couldn't be read to confirm it")
        return Identity(None, f"DMI says {names}, but the chassis readings don't match")
    return Identity(None, f"more than one variant matches: "
                          f"{', '.join(v.key for v in matched)}")


# -- the classes ---------------------------------------------------------------

def import_vendors() -> list[str]:
    """Import every module under vendors/chassis, brands and generic, so each
    @variant registers. Returns a problem for each module that fails."""
    problems = []
    for pkg_name in ("vendors.chassis", "vendors.brands", "vendors.generic"):
        try:
            pkg = importlib.import_module(pkg_name)
        except Exception as e:                   # noqa: BLE001 -- reported, not raised
            problems.append(f"{pkg_name}: {type(e).__name__}: {e}")
            continue
        for info in pkgutil.walk_packages(pkg.__path__, pkg_name + ".",
                                          onerror=lambda n: problems.append(
                                              f"{n}: could not be imported")):
            try:
                importlib.import_module(info.name)
            except Exception as e:               # noqa: BLE001
                problems.append(f"{info.name}: {type(e).__name__}: {e}")
    return problems


def class_problems(config: Config, classes: Mapping[str, type] | None = None) -> list[str]:
    """Every variant with a base_firmware has a class, every class has a
    variant, and each class has exactly the capabilities it declares."""
    from vendors import protocols
    if classes is None:
        classes = protocols.registered()
    problems = []
    for key, v in sorted(config.variants.items()):
        if v.base_firmware is not None and key not in classes:
            problems.append(f"{v.path}: variants/{key.rsplit('/', 1)[1]} has a "
                            f"base_firmware but no class registers @variant({key!r})")
    for key, cls in sorted(classes.items()):
        if key not in config.variants:
            problems.append(f"{cls.__module__}.{cls.__qualname__}: "
                            f"@variant({key!r}) names no variant in config/")
        elif config.variants[key].base_firmware is None:
            problems.append(f"{cls.__module__}.{cls.__qualname__}: "
                            f"@variant({key!r}) is a variant without base_firmware, "
                            f"which is never given a class")
        problems += protocols.check_class(cls)
    return problems


# -- detection -----------------------------------------------------------------

DMI = "/sys/class/dmi/id"
FIRMWARE_FIELDS = ("ec_firmware_release", "bios_version")


@dataclass(frozen=True)
class Detected:
    """What this machine is, and the object to drive it with, if any.

    `machine` is None whenever nothing may be written: the config is broken,
    no variant matches, or the variant is refused (no base_firmware). The
    daemon still starts and reads what it can; `why` says which.
    """
    machine: object | None                       # a MachineProtocol
    variant: Variant | None
    why: str
    error: str | None = None                     # a broken config or class, verbatim

    @property
    def name(self) -> str:
        if self.machine is not None:
            return self.machine.name
        return self.variant.name if self.variant is not None else "unidentified machine"


def read_dmi(fields, dmi_dir: str = DMI) -> dict[str, str]:
    """The first line of each DMI field; a missing field is left out."""
    out = {}
    for f in fields:
        try:
            with open(os.path.join(dmi_dir, f), encoding="utf-8", errors="replace") as fh:
                out[f] = fh.readline().strip()
        except OSError:
            pass
    return out


def _read_chassis(config: Config) -> Callable[[str], Mapping | None]:
    def read(name):
        pkg = importlib.import_module(f"vendors.chassis.{name}")
        return pkg.read_match(config.chassis[name])
    return read


def driver_adapter(chassis_name: str, chassis: Mapping, sys_root: str = "/"):
    """The chassis's DriverAdapter, or None when it declares no driver."""
    block = chassis.get("driver")
    if block is None:
        return None
    pkg = importlib.import_module(f"vendors.chassis.{chassis_name}.driver")
    return pkg.Driver(block, root=sys_root)


def detect(config_dir: str = CONFIG_DIR, dmi_dir: str = DMI,
           read_chassis: Callable[[str], Mapping | None] | None = None,
           classes: Mapping[str, type] | None = None,
           sys_root: str = "/") -> Detected:
    """Load config/, identify this machine, and build its class. Never raises.

    `classes` replaces the @variant registry (and the import of vendors/
    that fills it), for tests with their own config/. `sys_root` is where
    the driver adapter finds sys/."""
    from vendors import protocols
    try:
        config = load(config_dir)
    except ConfigError as e:
        return Detected(None, None, "the machine data in config/ is broken", str(e))

    problems = []
    if classes is None:
        problems += import_vendors()
        classes = protocols.registered()
    problems += class_problems(config, classes)
    if problems:
        return Detected(None, None, "the machine classes in vendors/ are broken",
                        "\n".join(problems))

    fields = {f for v in config.variants.values() for f in v.data["match"]["dmi"]}
    dmi = read_dmi(sorted(fields | set(FIRMWARE_FIELDS)), dmi_dir)
    ident = identify(config, dmi, read_chassis or _read_chassis(config))
    v = ident.variant
    if v is None:
        return Detected(None, None, ident.why)
    if v.refused:
        return Detected(None, v, v.refused)

    resolved = resolve(v, firmware_from_dmi(dmi))
    cls = classes[v.key]
    try:
        data = protocols.VariantData(
            key=v.key, name=v.name, chassis=config.chassis[v.chassis], data=resolved.data,
            firmware=protocols.FirmwareStatus(resolved.status, resolved.running, resolved.note),
            driver=driver_adapter(v.chassis, config.chassis[v.chassis], sys_root))
        machine = cls(data)
    except Exception as e:                       # noqa: BLE001 -- read-only, with the reason
        return Detected(None, v, f"{cls.__qualname__} could not be built",
                        f"{type(e).__name__}: {e}")
    return Detected(machine, v, ident.why)
