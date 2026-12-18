# SPDX-License-Identifier: MIT
"""Settings → Show logs: the server's log, live, in a pane on the right.

What the page has to get right is in its source: the stream read with the
token in a header (the route refuses it otherwise, and the URL would land
in the request log), the setting kept across windows, and every line
escaped before it reaches the DOM, since a log line carries whatever a
device or a path happened to say."""

import os
import unittest

from tests import REPO_ROOT

_UI = os.path.join(REPO_ROOT, "web", "legacy", "index.html")


class LogPaneTest(unittest.TestCase):

    def setUp(self):
        with open(_UI, encoding="utf-8") as fh:
            self.src = fh.read()

    def body(self, start, end):
        return self.src[self.src.index(start):self.src.index(end)]

    def test_settings_is_in_the_nav_with_the_toggle(self):
        self.assertIn("{id:'settings',name:'Settings'", self.src)
        self.assertIn("settings:svgI(", self.src)
        self.assertIn("settings:vSettings", self.src)
        self.assertIn('id="showlogs"', self.body("function vSettings", "// ── log pane"))

    def test_the_pane_sits_beside_the_content(self):
        layout = self.body('<div class="layout">', "<script>")
        self.assertLess(layout.index("</main>"), layout.index('id="logs"'))
        self.assertIn('id="logq"', layout)

    def test_streamed_with_the_token_in_a_header_not_the_url(self):
        body = self.body("async function logConnect", "function logMatch")
        self.assertIn("/api/logs/stream", body)
        self.assertIn("'X-HydroControl-Token':TOKEN", body)
        self.assertNotIn("new EventSource", self.src)
        self.assertIn("after=", body, "a reconnect resumes where it left off")

    def test_the_setting_is_kept(self):
        self.assertIn("localStorage.setItem(LOG_KEY", self.src)
        self.assertIn("if(loadShowLogs())setShowLogs(true)", self.src)

    def test_every_line_is_escaped(self):
        body = self.body("function logHl", "function logAtEnd")
        self.assertIn("esc(s)", body)
        self.assertIn("esc(s.slice(", body)
        self.assertIn("logHl(d.msg)", body)
        self.assertNotIn("${d.msg}", body)

    def test_the_pane_keeps_what_the_server_does(self):
        self.assertIn("LOG_MAX=5000", self.src)
        from hydroc.support import logs
        self.assertEqual(logs.RECENT_LINES, 5000)

    def test_following_is_what_the_reader_did_not_a_measure_per_line(self):
        """A line arriving mid-scroll used to snap the pane back down: it
        re-measured "near the end" on every line."""
        add = self.body("function logAdd", "function logRender")
        self.assertIn("if(L.follow)box.scrollTop=box.scrollHeight", add)
        self.assertNotIn("logAtEnd(box)", add)
        bind = self.body("function logBind()", "// ── telemetry paint")
        self.assertIn("'wheel'", bind)
        self.assertIn("L.follow=false", bind)

    def test_the_lines_scroll_with_a_visible_bar(self):
        self.assertIn(".loglines{flex:1;min-height:0;overflow-y:auto", self.src)
        self.assertIn(".loglines::-webkit-scrollbar{", self.src)

    def test_the_left_edge_drags_the_width_and_it_is_kept(self):
        self.assertIn('id="logsz" role="separator"', self.src)
        resize = self.body("function logBindResize", "function logBind()")
        self.assertIn("setPointerCapture", resize)
        self.assertIn("w0+(x0-ev.clientX)", resize)
        self.assertIn("ondblclick", resize)
        self.assertIn("ArrowLeft", resize)
        width = self.body("function logSetWidth", "function logBindResize")
        self.assertIn("localStorage.setItem(LOG_W_KEY", width)
        self.assertIn("Math.max(LOG_W_MIN,Math.min(w,logWidthMax()))", width)


if __name__ == "__main__":
    unittest.main()
