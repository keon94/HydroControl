# SPDX-License-Identifier: MIT
"""
engine.server.schema — the daemon's API as an OpenAPI document.

Built from the routers alone, with no daemon and no hardware, so it can be
written out anywhere (api/generate.py makes the clients from it).
The daemon itself doesn't serve it: the app turns /openapi.json off.

What FastAPI can't see is added here: which requests need the token. The
guard (engine.server.guard) checks it in the route class, not through a
FastAPI dependency, so the schema states it as a security scheme on every
POST and on the guarded GETs. And what it gets wrong is put right: an
event stream's events are its model, not strings.
"""

from __future__ import annotations

from fastapi import FastAPI

from engine import __version__
from engine.security import apitoken
from engine.server.guard import GUARDED_GETS
from engine.server.routes import ROUTERS

TITLE = "OpenChassis"
TOKEN_SCHEME = "token"
STREAM = "text/event-stream"


def build_schema() -> dict:
    """The OpenAPI document for every route the daemon serves."""
    app = FastAPI(title=TITLE, version=__version__)
    for router in ROUTERS:
        app.include_router(router)
    schema = app.openapi()
    _add_token(schema)
    _type_streams(schema)
    return schema


def _add_token(schema: dict) -> None:
    """State the token: a header on every POST and on the guarded GETs."""
    schema.setdefault("components", {})["securitySchemes"] = {
        TOKEN_SCHEME: {"type": "apiKey", "in": "header", "name": apitoken.HEADER,
                       "description": "The daemon's token, in /run/openchassis/token "
                                      "(readable by whoever is at the keyboard)."}}
    for path, ops in schema["paths"].items():
        for method, op in ops.items():
            if method == "post" or (method == "get" and path in GUARDED_GETS):
                op["security"] = [{TOKEN_SCHEME: []}]


def _type_streams(schema: dict) -> None:
    """An event stream's schema is its events' model: FastAPI adds "type":
    "string" beside the model's $ref, as for any reply that isn't JSON,
    and the two can't both hold; or, for its own streams, puts it in
    itemSchema."""
    for ops in schema["paths"].values():
        for op in ops.values():
            for reply in op.get("responses", {}).values():
                content = reply.get("content", {}).get(STREAM, {})
                _item_as_schema(content)
                stream = content.get("schema", {})
                if "$ref" in stream:
                    stream.pop("type", None)


def _item_as_schema(content: dict) -> None:
    """FastAPI's own event streams describe each event as OpenAPI 3.2's
    itemSchema, its data's model inside; the generators read `schema`, so
    the data's model goes there (as the log stream's always has)."""
    item = content.pop("itemSchema", None)
    data = (item or {}).get("properties", {}).get("data", {}).get("contentSchema")
    if data is not None:
        data.pop("title", None)
        content["schema"] = data
