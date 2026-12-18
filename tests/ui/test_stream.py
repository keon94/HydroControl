# SPDX-License-Identifier: MIT
"""The daemon's event stream as the desktop shells read it (desktop/stream)."""

import unittest

from desktop.stream.sse import SseParser


class Sse(unittest.TestCase):
    """The stream read a line at a time: an event ends at a blank line."""

    def feed(self, *lines: str) -> list[dict]:
        parser = SseParser()
        return [e for line in lines if (e := parser.feed(line)) is not None]

    def test_an_event_once_its_blank_line_ends_it(self):
        self.assertEqual(self.feed('data: {"kind": "changed"}'), [])
        self.assertEqual(self.feed('data: {"kind": "changed"}', ""), [{"kind": "changed"}])

    def test_data_over_lines_is_joined(self):
        self.assertEqual(self.feed('data: {"kind":', 'data: "stats"}', ""), [{"kind": "stats"}])

    def test_pings_and_other_fields_are_skipped(self):
        self.assertEqual(self.feed(": ping", "", "event: x", "id: 3", 'data: {"a": 1}', ""),
                         [{"a": 1}])

    def test_data_that_isnt_a_json_object_is_dropped(self):
        self.assertEqual(self.feed("data: nope", "", "data: [1]", "", 'data: {"b": 2}', ""),
                         [{"b": 2}])
