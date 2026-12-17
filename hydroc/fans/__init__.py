# SPDX-License-Identifier: MIT
"""The machine's fans: their curves as the engine checks them (curves),
whether those can be read right now (state), the named profiles of curves,
one set per cooling (profiles), what the UI is told about them (status),
and the service that saves, chooses and puts profiles in force (service).

curves and state are the leaves: they lean on vendors' records and the
events hub alone, so hydroc.core.hardware checks and guards fan writes
with them. The rest build on the hardware.
"""
