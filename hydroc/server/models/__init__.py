# SPDX-License-Identifier: MIT
"""
hydroc.server.models — every request and reply of the daemon's API, as a
declared shape: a module per part of the machine, as the routes are, and
the shapes they share in base and settings.

These are the API's, not the engine's: the services keep their records and
dicts, and a model takes what a service gives (model_validate) or gives a
service what it takes. Each refuses a key it doesn't declare, so a reply
that grows one fails its tests rather than reaching a client untyped.
"""
