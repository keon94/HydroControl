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
`identify()` takes the DMI strings, that reader and the CPU and GPUs read
(vendors/silicon.py) as arguments, so it can be tested without hardware;
`detect()` (at the end) wires in the real ones and builds the machine's
class.

The rules past the schema:

- Mapping keys are strings, and never repeat. PyYAML turns `0x10:` into the
  integer 16, which JSON Schema skips without checking, and keeps the last of
  two equal keys without a word.
- A file sits at the path its brand and family name: brands/<brand>/<family>.
- Variants are a list. Each entry names its model, CPU and GPU makers,
  and the CPU and GPU models that share its data (model, cpu_vendor,
  cpu_models, gpu_vendor, gpu_models). No machine fits two: two entries of
  one model and makers share no CPU model or no GPU model.
- A register's fields fit in it and don't overlap; `width` comes with
  `endian`; a table (`length`) has no fields; no two registers share a byte.
- A value selects or reads as one mode only; `mode_cycle` lists modes; a
  mode's built-in CPU limits are the variant's cpu_power limits, in range.
- A CPU power limit's min_w is at most its max_w.
- Firmware: a variant's EC and BIOS sections are each checked against
  their own combined schema ($defs/ec, $defs/bios of every level that has
  one), then the variant with both flattened in passes the checks above.
  A range's min is at most its max.
- Patches, per section: every key already in the section; no two ranges
  of one section overlap, the section's own included; and the section with
  each patch applied passes its schema and the variant every check above.
- Whatever the chassis package's `check()` adds.
- A machine file in patches/brands/<brand>/<family>-<variant>.h names a
  variant whose chassis declares a driver, and passes that chassis's
  `driver.problems()`: known flags, a DMI match the driver binds the
  variant with, and no rw register the driver writes.
"""

from __future__ import annotations

import copy
import importlib
import importlib.util
import os
import pkgutil
import re
from dataclasses import replace
from typing import Callable, Mapping

from vendors import silicon
from vendors.models import (PARTS, Config, Detected, Firmware, Identity,
                            KeyboardSpec, PanelProfile, Peripherals, RegisterSet,
                            Resolved, Schemas, Silicon, Variant, VariantData,
                            VersionRange)

CONFIG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "config")

DRAFT = "https://json-schema.org/draft/2020-12/schema"
CORE_ID = "urn:openchassis:schema:core"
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

def _validator(schemas: Schemas, schema: dict):
    """A validator for `schema`, resolving references across every level."""
    from jsonschema import Draft202012Validator
    return Draft202012Validator(schema, registry=schemas.registry)


def _libraries():
    try:
        from jsonschema import Draft202012Validator   # noqa: F401 -- 4.0
        import referencing                            # noqa: F401 -- 4.18
    except ImportError as e:
        raise ConfigError([f"jsonschema 4.18 or later is not installed ({e})"]) from e
    if importlib.util.find_spec("natsort") is None:  # firmware versions (VersionRange)
        raise ConfigError(["natsort is not installed"])


def load_schemas(config_dir: str = CONFIG_DIR) -> Schemas:
    _libraries()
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
        chassis[name] = read(path, f"urn:openchassis:schema:chassis:{name}")
    brands = {}
    for name, path in _yaml_files(os.path.join(sdir, "brands")):
        brands[name] = read(path, f"urn:openchassis:schema:brand:{name}")
    if problems:
        raise ConfigError(problems)

    docs = [core, *chassis.values(), *brands.values()]
    registry = Registry().with_resources(
        (d["$id"], Resource.from_contents(d)) for d in docs)
    return Schemas(core=core, chassis=chassis, brands=brands, registry=registry)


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


def load_checked(path: str, schema: str):
    """One YAML file that stands alone, checked against its own schema
    (config/app.yaml, say). ConfigError if it can't be read or isn't valid."""
    _libraries()
    from jsonschema import Draft202012Validator
    doc = load_yaml(path)
    problems = _schema_problems(Draft202012Validator(load_yaml(schema)), doc,
                            os.path.basename(path))
    if problems:
        raise ConfigError(problems)
    return doc


# -- the data ------------------------------------------------------------------

def patches_dir_for(config_dir: str) -> str:
    """patches/ sits beside config/, in the checkout and in the deployed copy."""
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
        v = _validator(schemas, {"$ref": f"urn:openchassis:schema:chassis:{name}#/$defs/chassis"})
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


def _entry_problems(data: dict, *, where: str, chassis: str, variant_schema,
                    sections: dict) -> list[str]:
    """One variant entry, checked in order: its schema, each firmware
    section's, then the rules past the schema, then its patches. Each step
    runs only on what the one before passed."""
    found = _schema_problems(variant_schema, data, where)
    for part in PARTS if not found else ():
        found += _schema_problems(sections[part], data[part], f"{where}/{part}")
        found += _range_problems(data[part]["versions"], f"{where}/{part}/versions")
    if not found:
        found = _variant_problems(flatten(data), where, chassis)
    if not found:
        found = _patch_problems(data, where, sections, chassis)
    return found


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

    levels = [CORE_ID, f"urn:openchassis:schema:chassis:{chassis}",
              f"urn:openchassis:schema:brand:{brand_dir}"]
    problems += _schema_problems(_validator(schemas, _combined(*levels)), doc, rel)
    if problems:                    # brand, family, chassis may not be strings
        raise ConfigError(problems)

    variant_schema = _validator(schemas, _combined(*(f"{lv}#/$defs/variant" for lv in levels)))
    docs = (schemas.core, schemas.chassis[chassis], schemas.brands[brand_dir])
    sections = {part: _validator(schemas, _combined(
        *(f"{lv}#/$defs/{part}" for lv, d in zip(levels, docs) if part in d.get("$defs", {}))))
        for part in PARTS}
    shared = {k: v for k, v in doc.items() if k != "variants"}
    problems += _dock_problems(brand_dir, shared, rel)
    entries, found = _entries(doc["variants"], rel)
    problems += found
    out = []
    for name, data in entries:
        found = _entry_problems(data, where=f"{rel}: variants/{name}", chassis=chassis,
                                variant_schema=variant_schema, sections=sections)
        if found:
            problems += found
            continue
        prefix = f"{slug(brand)}/{slug(family)}/"
        out.append(Variant(key=prefix + name, path=rel, brand=brand, family=family,
                           chassis=chassis, data=data, family_data=shared))
    if problems:
        raise ConfigError(problems)
    return out


# -- the machine files in patches/ ---------------------------------------------

IDENTITY = ("model", "cpu_vendor", "cpu_models", "gpu_vendor", "gpu_models")


def variant_name(data: Mapping) -> str | None:
    """An entry's part of the variant key: its model and makers, and the
    CPU and GPU models it was measured on (the first of each), joined by
    "-"; None unless it has them all."""
    model, cpu_vendor, cpu_models, gpu_vendor, gpu_models = (data.get(k) for k in IDENTITY)
    parts = [model, cpu_vendor, _first(cpu_models), gpu_vendor, _first(gpu_models)]
    return "-".join(parts) if all(isinstance(p, str) for p in parts) else None


def _first(models) -> str | None:
    return models[0] if isinstance(models, list) and models else None


def _entries(raw: list, rel: str) -> tuple[list[tuple[str, dict]], list[str]]:
    """The family's variants as (name, data), and the problems: an entry
    without its identity fields, or one a machine could fit as well as an
    earlier one (same model and makers, a CPU model and a GPU model in
    common)."""
    problems, out = [], []
    for i, data in enumerate(raw):
        name = variant_name(data)
        if name is None:
            problems.append(f"{rel}: variants/{i}: needs all of {', '.join(IDENTITY)}")
            continue
        other = next((n for n, d in out if _overlap(d, data)), None)
        if other is not None:
            problems.append(f"{rel}: variants/{name}: a machine could fit it and "
                            f"variants/{other} alike: same model and makers, and a "
                            f"CPU model and a GPU model in common")
        else:
            out.append((name, data))
    return out, problems


def _overlap(a: Mapping, b: Mapping) -> bool:
    """Whether one machine could be both entries, by their identity fields."""
    return (all(a[k] == b[k] for k in ("model", "cpu_vendor", "gpu_vendor"))
            and bool(set(a["cpu_models"]) & set(b["cpu_models"]))
            and bool(set(a["gpu_models"]) & set(b["gpu_models"])))


def driver_file_name(key: str) -> tuple[str, str]:
    """patches/brands/<brand>/<family>-<variant>.h, as (brand, file name)."""
    brand, family, variant = key.split("/")
    return brand, f"{family}-{variant}.h"


def _driver_files(variants: dict[str, Variant], chassis_files: dict,
                  pdir: str) -> tuple[dict[str, Variant], list[str]]:
    """Find each variant's machine file, and have its chassis check it.

    A variant without one relies on the stock driver. A file is a problem
    when it names no variant, its chassis declares no
    driver, or its chassis package finds fault with it."""
    problems = []
    out = dict(variants)
    expected = {driver_file_name(key): key for key in variants}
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
            out[key], found = _with_driver(variants[key], path, rel, chassis_files)
            problems += found
    return out, problems


def _with_driver(v: Variant, path: str, rel: str,
                 chassis_files: dict) -> tuple[Variant, list[str]]:
    """`v` with the machine file at `path`, and what its chassis finds wrong."""
    driver = chassis_files[v.chassis].get("driver")
    if driver is None:
        return v, [f"{rel}: chassis {v.chassis!r} declares no driver"]
    pkg = importlib.import_module(f"vendors.chassis.{v.chassis}.driver")
    try:
        with open(path, encoding="utf-8") as fh:
            machine = pkg.parse(fh.read())
    except (OSError, UnicodeDecodeError, ValueError) as e:
        return v, [f"{rel}: {e}"]
    sets = [RegisterSet("", v.data["ec"].get("registers", {}))]
    for i, patch in enumerate(v.data.get("patches", {}).get("ec", [])):
        sets.append(RegisterSet(f"patches/ec/{i} applied: ",
                                merge(v.data["ec"], patch).get("registers", {})))
    problems = pkg.problems(machine, driver, flatten(v.data), sets, rel)
    return replace(v, driver_file=path, driver_flags=machine.flags), problems


# -- the rules past the schema -------------------------------------------------

def _dock_problems(brand: str, shared: dict, where: str) -> list[str]:
    """The brand package's rules for the family's dock, if it has one."""
    if "dock" not in shared:
        return []
    try:
        check = importlib.import_module(f"vendors.brands.{brand}").dock_problems
    except (ImportError, AttributeError):
        return [f"{where}: dock: vendors/brands/{brand}/ has no dock code"]
    return check(shared["dock"], f"{where}: dock")


def _peripheral_problems(v: dict, where: str) -> list[str]:
    from vendors import components
    bar = v.get("peripherals", {}).get("lightbar")
    return components.lightbar_problems(bar, f"{where}: peripherals/lightbar") if bar else []


def _variant_problems(v: dict, where: str, chassis: str) -> list[str]:
    """The rules past the schema, on the variant flattened (flatten())."""
    return _register_problems(v.get("registers", {}), f"{where}/ec") + \
        _mode_problems(v, f"{where}/ec") + _power_problems(v, where) + \
        _chassis_problems(chassis, v, where) + \
        _peripheral_problems(v, where)


def _range_problems(versions: list, where: str) -> list[str]:
    r = VersionRange.of(versions)
    if r.backwards:
        return [f"{where}: {r.lo!r} is above {r.hi!r}, so it holds no version"]
    return []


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
    for name, m in modes.items():
        if "cpu_power" in m:
            problems += _mode_cpu_problems(m["cpu_power"], v.get("cpu_power"),
                                           f"{where}/modes/{name}/cpu_power")
    cycle = v.get("mode_cycle")
    if cycle is not None:
        if not modes:
            problems.append(f"{where}/mode_cycle: there are no modes")
        for m in cycle:
            if modes and m not in modes:
                problems.append(f"{where}/mode_cycle: {m!r} is not one of modes")
    return problems


def _mode_cpu_problems(watts: Mapping, cp: Mapping | None, where: str) -> list[str]:
    """A mode's built-in CPU limits: the variant's limits, every one, each in
    its range, none below one listed before it."""
    if cp is None:
        return [f"{where}: the variant has no cpu_power"]
    limits = cp["limits"]
    if set(watts) != set(limits):
        return [f"{where}: names {sorted(watts)}, but cpu_power has {sorted(limits)}"]
    out, floor = [], None
    for lid, lim in limits.items():
        w = watts[lid]
        if not lim["min_w"] <= w <= lim["max_w"]:
            out.append(f"{where}/{lid}: {w} W is outside {lim['min_w']}-{lim['max_w']} W")
        if floor is not None and w < floor[1]:
            out.append(f"{where}/{lid}: {w} W is below {floor[0]}'s {floor[1]} W")
        floor = (lid, w)
    return out


def field_problems(registers: Mapping, ref: Mapping, where: str) -> list[str]:
    """A {register, field} that names a register and field the variant has."""
    reg = registers.get(ref["register"])
    if reg is None:
        return [f"{where}: no register {ref['register']!r}"]
    if "field" in ref and ref["field"] not in reg.get("fields", {}):
        return [f"{where}: {ref['register']} has no field {ref['field']!r}"]
    return []


def _range_problem(block: Mapping, lo: str, hi: str, where: str) -> list[str]:
    return [f"{where}: {lo} {block[lo]} is above {hi} {block[hi]}"] \
        if block[lo] > block[hi] else []


def _cpu_power_problems(cp: Mapping, regs: Mapping, where: str) -> list[str]:
    """Each limit's range, and its route naming exactly the limits."""
    out = []
    for lid, lim in cp["limits"].items():
        out += _range_problem(lim, "min_w", "max_w", f"{where}/limits/{lid}")
    route = cp[cp["via"]]
    per = route["commands"] if cp["via"] == "smu" else route["registers"]
    if set(per) != set(cp["limits"]):
        out.append(f"{where}/{cp['via']}: names limits {sorted(per)}, but "
                   f"limits has {sorted(cp['limits'])}")
    if cp["via"] == "ec":
        out += field_problems(regs, route["latch"], f"{where}/ec/latch")
        for lid, r in route["registers"].items():
            at = f"{where}/ec/registers/{lid}"
            out += field_problems(regs, r, at)
            if "half_scale" in r:
                out += field_problems(regs, r["half_scale"], f"{at}/half_scale")
    return out


def _power_problems(v: dict, where: str) -> list[str]:
    """The power and temperature blocks (core.yaml's cpu_power, gpu_power
    and cpu_temp_limit): ranges the right way round, and every register
    and field a route names, the variant's."""
    regs = v.get("registers", {})
    out = []
    if (cp := v.get("cpu_power")) is not None:
        out += _cpu_power_problems(cp, regs, f"{where}/cpu_power")
    if (gp := v.get("gpu_power")) is not None:
        out += _range_problem(gp, "min_w", "max_w", f"{where}/gpu_power")
        if gp["via"] == "ec":
            out += field_problems(regs, gp["ec"]["latch"], f"{where}/gpu_power/ec/latch")
    if (tl := v.get("cpu_temp_limit")) is not None:
        at = f"{where}/cpu_temp_limit"
        out += _range_problem(tl, "min_c", "max_c", at)
        if tl["via"] == "ec":
            e = tl["ec"]
            for f in ("offset", "enable"):
                out += field_problems(regs, {"register": e["register"], "field": e[f]},
                                      f"{at}/ec/{f}")
    return out


# What a section has besides the data it holds; never flattened in.
SECTION_ONLY = ("versions", "description")


def _patch_problems(v: dict, where: str, sections: Mapping, chassis: str) -> list[str]:
    """Each section's patches, checked alone and applied."""
    problems = []
    for part in PARTS:
        base = v[part]
        seen = [("the section's own", VersionRange.of(base["versions"]))]
        for i, patch in enumerate(v.get("patches", {}).get(part, [])):
            at = f"{where}/patches/{part}/{i}"
            r = VersionRange.of(patch["versions"])
            problems += _range_problems(patch["versions"], f"{at}/versions")
            problems += [f"{at}: versions {r} overlap {name} ({other})"
                         for name, other in seen if r.overlaps(other)]
            seen.append((f"patch {i}", r))
            body = {k: val for k, val in patch.items() if k not in SECTION_ONLY}
            problems += _not_in_base(body, base, at)
            if problems:
                continue
            applied = merge(base, patch)
            found = _schema_problems(sections[part], applied, f"{at} applied")
            problems += found or _variant_problems(flatten(v, **{part: applied}),
                                                   f"{at} applied", chassis)
    return problems


def _not_in_base(patch: dict, base: dict, at: str) -> list[str]:
    """A patch changes the section; it never adds to it."""
    problems = []
    for k, val in patch.items():
        if k not in base:
            problems.append(f"{at}/{k}: not in the section; a patch can only change what is there")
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

def flatten(data: Mapping, **sections: Mapping) -> dict:
    """The variant as its class sees it: identity, then the EC and BIOS
    sections' data side by side. `sections` replaces the variant's own
    (a section with a patch applied)."""
    out = {k: copy.deepcopy(val) for k, val in data.items()
           if k not in (*PARTS, "patches", "refused", "untested")}
    for part in PARTS:
        section = sections.get(part, data[part])
        out.update({k: copy.deepcopy(val) for k, val in section.items()
                    if k not in SECTION_ONLY})
    return out


def _resolve_part(variant: Variant, part: str, version: str | None) -> tuple[dict, str]:
    """One section for `version`: as written within its versions, with
    the patch whose versions hold it, else as written and unverified."""
    base = variant.data[part]
    if version in variant.versions(part):
        return base, "base"
    for patch in variant.data.get("patches", {}).get(part, []):
        if version in VersionRange.of(patch["versions"]):
            return merge(base, patch), "patch"
    return base, "unverified"


def resolve(variant: Variant, running: Firmware | None) -> Resolved:
    """The data to use on `running` firmware: each section resolved on its
    own firmware's version (_resolve_part), then flattened. The class's
    own checks on the hardware still catch firmware that doesn't respond
    as measured."""
    if variant.refused:
        raise ValueError(variant.refused)
    ec, ec_status = _resolve_part(variant, "ec", running.ec if running else None)
    bios, bios_status = _resolve_part(variant, "bios", running.bios if running else None)
    return Resolved(variant, flatten(variant.data, ec=ec, bios=bios),
                    ec_status, bios_status, running)


def firmware_from_dmi(dmi: Mapping[str, str]) -> Firmware | None:
    """The running firmware from DMI fields; None if neither can be read."""
    ec, bios = dmi.get("ec_firmware_release", "").strip(), dmi.get("bios_version", "").strip()
    return Firmware(ec or None, bios or None) if ec or bios else None


# -- identification ------------------------------------------------------------

def dmi_fields(config: Config) -> list[str]:
    """Every DMI field some variant matches on, and the firmware's."""
    fields = {f for v in config.variants.values() for f in v.data["match"]["dmi"]}
    return sorted(fields | set(FIRMWARE_FIELDS))


def dmi_matches(config: Config, dmi: Mapping[str, str]) -> list[Variant]:
    """The variants whose DMI strings all match."""
    return [v for v in config.variants.values()
            if all(dmi.get(f, "").strip() in accepted
                   for f, accepted in v.data["match"]["dmi"].items())]


def candidates(config: Config, dmi: Mapping[str, str],
               hardware: Silicon | None = None) -> list[Variant]:
    """The variants whose DMI strings all match and whose CPU and GPU fit
    `hardware` (vendors.silicon.read(); None, not checked). This
    never identifies a machine alone (a firmware flash can blank DMI); it
    is for what must decide before the chassis can be read, such as the
    installer."""
    found = dmi_matches(config, dmi)
    return found if hardware is None else [v for v in found if silicon.fits(hardware, v.data)]


def identify(config: Config, dmi: Mapping[str, str],
             read_chassis: Callable[[str], Mapping[str, object] | None],
             hardware: Silicon | None = None) -> Identity:
    """Exactly one variant whose DMI strings, CPU and GPU, and chassis
    readings all match. `hardware`: see candidates().

    `dmi` maps DMI field names to their contents. `read_chassis(name)` returns
    what that chassis's transport reads for `match.chassis` (on Uniwill,
    {"project_id": ...}), or None if it can't be read. It is called only for
    chassis with a DMI candidate, once each. A chassis that can't be read
    matches nothing: DMI strings alone can be blanked by a firmware flash.
    """
    by_dmi = dmi_matches(config, dmi)
    if not by_dmi:
        return Identity(None, "no variant's DMI strings match this machine")
    found = candidates(config, dmi, hardware)
    if not found:
        gpus = "; ".join(f"{g.vendor} {g.name}".strip() for g in hardware.gpus)
        return Identity(None, f"DMI says {', '.join(v.name for v in by_dmi)}, but "
                              f"none of those has this machine's CPU and GPU "
                              f"(CPU: {hardware.cpu_name or hardware.cpu_vendor or '?'}; "
                              f"GPUs: {gpus or 'none seen'})")

    readings: dict[str, Mapping | None] = {}
    for v in found:
        if v.chassis not in readings:
            try:
                readings[v.chassis] = read_chassis(v.chassis)
            except Exception:                    # noqa: BLE001 -- unreadable is "no"
                readings[v.chassis] = None

    def chassis_ok(v):
        got = readings[v.chassis]
        want = v.data["match"].get("chassis", {})
        return got is not None and all(got.get(k) == val for k, val in want.items())

    matched = [v for v in found if chassis_ok(v)]
    names = ", ".join(v.name for v in found)
    if len(matched) == 1:
        return Identity(matched[0], f"DMI and {matched[0].chassis} chassis readings")
    if not matched:
        unread = sorted(c for c, r in readings.items() if r is None)
        if unread:
            return Identity(None, f"DMI says {names}, but the {', '.join(unread)} "
                                  f"chassis couldn't be read to confirm it", checked=False)
        return Identity(None, f"DMI says {names}, but the chassis readings don't match")
    return Identity(None, f"more than one variant matches: "
                          f"{', '.join(v.key for v in matched)}", checked=False)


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
    """Every variant not refused has a class, every class has a variant,
    and each class has exactly the capabilities it declares."""
    from vendors import protocols
    if classes is None:
        classes = protocols.registered()
    problems = []
    for key, v in sorted(config.variants.items()):
        if not v.refused and key not in classes:
            problems.append(f"{v.path}: variants/{key.rsplit('/', 1)[1]} is not "
                            f"refused, but no class registers @variant({key!r})")
    for key, cls in sorted(classes.items()):
        if key not in config.variants:
            problems.append(f"{cls.__module__}.{cls.__qualname__}: "
                            f"@variant({key!r}) names no variant in config/")
        elif config.variants[key].refused:
            problems.append(f"{cls.__module__}.{cls.__qualname__}: "
                            f"@variant({key!r}) is a refused variant, "
                            f"which is never given a class")
        problems += protocols.check_class(cls)
    return problems


# -- detection -----------------------------------------------------------------

DMI = "/sys/class/dmi/id"
FIRMWARE_FIELDS = ("ec_firmware_release", "bios_version")


def read_hardware(root: str = "/") -> Silicon:
    """The running machine's CPU and GPUs (vendors/silicon.py), for
    candidates() and identify()."""
    return silicon.read(root)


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


def kernel_adapters(sys_root: str = "/") -> tuple:
    """What Linux itself offers every machine, asked after its class and
    its chassis's driver (vendors.protocols)."""
    from vendors.generic.cpufreq import CpuFreq
    return (CpuFreq(root=sys_root),)


def peripherals(v: Variant, chassis: Mapping) -> Peripherals:
    """What variant `v` has besides its EC, with an adapter for each device
    whose code is in vendors/. `chassis` is its chassis file."""
    from vendors import components
    p = v.data.get("peripherals", {})
    pp = chassis.get("panel_profile")
    dock = v.family_data.get("dock")
    return Peripherals(
        keyboard=KeyboardSpec.of(p["keyboard"]) if "keyboard" in p else None,
        lightbar=components.lightbar(p["lightbar"]) if "lightbar" in p else None,
        panel=PanelProfile(pp["url"], pp["source"]) if pp else None,
        dock=(importlib.import_module(f"vendors.brands.{slug(v.brand)}").dock(dock)
              if dock is not None else None))


def detect(config_dir: str = CONFIG_DIR, dmi_dir: str = DMI,
           read_chassis: Callable[[str], Mapping | None] | None = None,
           classes: Mapping[str, type] | None = None,
           sys_root: str = "/") -> Detected:
    """Load config/, identify this machine, and build its class. Never raises.

    `classes` replaces the @variant registry (and the import of vendors/
    that fills it), for tests with their own config/. `sys_root` is where
    the driver adapter, and the CPU and GPU makers, are read under."""
    from vendors import protocols
    try:
        config = load(config_dir)
    except ConfigError as e:
        return Detected(None, None, "the machine data in config/ is broken", str(e),
                        checked=False)

    problems = []
    if classes is None:
        problems += import_vendors()
        classes = protocols.registered()
    problems += class_problems(config, classes)
    if problems:
        return Detected(None, None, "the machine classes in vendors/ are broken",
                        "\n".join(problems), checked=False)

    dmi = read_dmi(dmi_fields(config), dmi_dir)
    ident = identify(config, dmi, read_chassis or _read_chassis(config),
                     read_hardware(sys_root))
    v = ident.variant
    if v is None:
        return Detected(None, None, ident.why, checked=ident.checked)
    if v.refused:
        return Detected(None, v, v.refused)

    resolved = resolve(v, firmware_from_dmi(dmi))
    cls = classes[v.key]
    try:
        data = VariantData(
            key=v.key, name=v.name, chassis=config.chassis[v.chassis], data=resolved.data,
            firmware=resolved.status(),
            driver=driver_adapter(v.chassis, config.chassis[v.chassis], sys_root),
            peripherals=peripherals(v, config.chassis[v.chassis]),
            kernel=kernel_adapters(sys_root))
        machine = cls(data)
    except Exception as e:                       # noqa: BLE001 -- read-only, with the reason
        return Detected(None, v, f"{cls.__qualname__} could not be built",
                        f"{type(e).__name__}: {e}", checked=False)
    return Detected(machine, v, ident.why)
