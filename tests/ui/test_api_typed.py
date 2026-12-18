# SPDX-License-Identifier: MIT
"""Every request and reply the daemon's API has is a declared shape: no
free-form object, no array of unknown items, no list of lists. What the
clients are generated from (web/client, desktop/client) is only as typed as this."""

import unittest

from hydroc.server.schema import build_schema

REF = "#/components/schemas/"


class _Walk:
    """Every schema reachable from the operations, each named model once,
    and what's untyped in them, by where it is."""

    def __init__(self, schema: dict) -> None:
        self.models = schema.get("components", {}).get("schemas", {})
        self.seen: set[str] = set()
        self.found: list[str] = []

    def visit(self, node: dict, where: str) -> None:
        ref = node.get("$ref")
        if ref:
            name = ref.removeprefix(REF)
            if name not in self.seen:
                self.seen.add(name)
                self.visit(self.models[name], name)
            return
        for key in ("anyOf", "oneOf", "allOf"):
            for i, sub in enumerate(node.get(key, ())):
                self.visit(sub, f"{where}|{i}")
        kind = node.get("type")
        if kind == "object" or "properties" in node:
            self._object(node, where)
        elif kind == "array":
            self._array(node, where)
        elif kind is None and not ({"anyOf", "oneOf", "allOf", "const", "enum"} & node.keys()):
            self.found.append(f"{where}: any value")

    def _object(self, node: dict, where: str) -> None:
        for name, sub in node.get("properties", {}).items():
            self.visit(sub, f"{where}.{name}")
        extra = node.get("additionalProperties")
        if isinstance(extra, dict):
            self.visit(extra, f"{where}[*]")
        elif not node.get("properties"):
            self.found.append(f"{where}: object of anything")
        elif extra is True:
            self.found.append(f"{where}: open to any other key")

    def _array(self, node: dict, where: str) -> None:
        items = node.get("items")
        if "prefixItems" in node or not isinstance(items, dict):
            self.found.append(f"{where}: list of anything, or a tuple")
            return
        target = self.models.get(items.get("$ref", "").removeprefix(REF), items)
        if target.get("type") == "array":
            self.found.append(f"{where}: list of lists")
        self.visit(items, f"{where}[]")


def untyped(schema: dict) -> list[str]:
    """Where `schema`'s operations take or give a value of no declared shape."""
    walk = _Walk(schema)
    for path, ops in schema["paths"].items():
        for method, op in ops.items():
            at = f"{method.upper()} {path}"
            body = op.get("requestBody", {}).get("content", {})
            for media in body.values():
                walk.visit(media.get("schema", {}), f"{at} body")
            reply = op.get("responses", {}).get("200", {}).get("content", {})
            if not reply:
                walk.found.append(f"{at}: no reply declared")
            for media in reply.values():
                walk.visit(media.get("schema", {}), f"{at} reply")
    return walk.found


class ApiIsTypedTest(unittest.TestCase):
    def test_nothing_is_untyped(self):
        found = untyped(build_schema())
        self.assertEqual(found, [], "\n" + "\n".join(found))

    def test_the_walk_finds_what_it_should(self):
        bad = {"paths": {"/x": {"post": {
            "requestBody": {"content": {"application/json": {"schema": {"type": "object"}}}},
            "responses": {"200": {"content": {"application/json": {"schema": {
                "type": "array", "items": {"type": "array", "items": {"type": "integer"}}}}}}}}}}}
        self.assertEqual(len(untyped(bad)), 2)
