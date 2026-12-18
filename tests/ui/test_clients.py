# SPDX-License-Identifier: MIT
"""The daemon's API clients (web/client, desktop/client): made from the schema the routes
give, kept current with them, and never made as root."""

import os
import unittest
from unittest import mock

from hydroc.security import apitoken
from hydroc.server.guard import GUARDED_GETS
from hydroc.server.schema import TOKEN_SCHEME, build_schema
from api import generate


class ClientsAreCurrentTest(unittest.TestCase):
    def test_the_committed_schema_matches_the_routes(self):
        self.assertTrue(generate.current(generate.schema_text()),
                        "the clients are older than the routes: run `make clients` "
                        "and commit what it changes")

    def test_both_clients_are_there(self):
        for path in (os.path.join(generate.TS_DIR, generate.TS_OUT, "sdk.gen.ts"),
                     os.path.join(generate.PY_DIR, generate.PY_PACKAGE, "client.py")):
            self.assertTrue(os.path.isfile(path), path)


class SchemaTest(unittest.TestCase):
    def setUp(self):
        self.schema = build_schema()
        self.ops = [(path, method, op) for path, ops in self.schema["paths"].items()
                    for method, op in ops.items()]

    def test_operations_are_named_by_part_then_function(self):
        ids = [op["operationId"] for _p, _m, op in self.ops]
        self.assertEqual(len(ids), len(set(ids)))
        for _path, _method, op in self.ops:
            self.assertTrue(op["operationId"].startswith(op["tags"][0] + "_"), op)

    def test_writes_and_guarded_reads_need_the_token(self):
        scheme = self.schema["components"]["securitySchemes"][TOKEN_SCHEME]
        self.assertEqual(scheme["name"], apitoken.HEADER)
        for path, method, op in self.ops:
            guarded = method == "post" or path in GUARDED_GETS
            self.assertEqual("security" in op, guarded, f"{method} {path}")

    def test_it_needs_no_daemon(self):
        # Built from the routers alone: nothing to start, nothing read.
        with mock.patch("hydroc.server.daemon.Daemon", side_effect=AssertionError):
            build_schema()


class NeverAsRootTest(unittest.TestCase):
    def test_root_is_refused_before_anything_runs(self):
        with mock.patch.object(generate.os, "geteuid", return_value=0), \
                mock.patch.object(generate, "generate") as made:
            with self.assertRaises(generate.GenerateError):
                generate.main([])
        made.assert_not_called()


if __name__ == "__main__":
    unittest.main()
