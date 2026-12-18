# SPDX-License-Identifier: MIT
"""What the window's status page says when the daemon is not up
(desktop/window/launch.py). A newcomer meets this page before anything else,
so the table is pinned here, without a display."""

import unittest

from desktop.window.launch import launch_state, sort_findings
from desktop.window.models import Action, Check, LaunchReport
from hydroc.support.health import REPAIR_MODULE


def found(name, *, ok=False, repair=None, optional=False, unknown=False):
    return {"name": name, "ok": ok, "detail": f"{name} is off", "remedy": "do this",
            "repair": repair, "optional": optional, "unknown": unknown}


class SortFindingsTest(unittest.TestCase):

    def test_each_finding_goes_where_it_stands_in_the_way(self):
        rep = sort_findings([
            found("supported model"),
            found("platform module", repair=REPAIR_MODULE),
            found("acpi_call"),
            found("keyboard RGB"),
            found("lightbar", optional=True),
            found("fans", ok=True),
            found("battery charge modes"),
            found("ryzen_smu", unknown=True),
        ])
        self.assertEqual(rep.fatal.name, "supported model")
        self.assertEqual([c.name for c in rep.blockers], ["platform module", "acpi_call"])
        self.assertEqual([c.name for c in rep.degraded], ["keyboard RGB"])


class LaunchStateTest(unittest.TestCase):

    def test_the_wrong_machine_offers_nothing_to_press(self):
        st = launch_state(LaunchReport(fatal=Check("supported model", "not a HYDROC")))
        self.assertEqual(st.title, "This machine isn't supported")
        self.assertIsNone(st.action)
        self.assertIsNone(st.primary)

    def test_what_can_be_repaired_is_offered_first(self):
        st = launch_state(LaunchReport(blockers=(
            Check("acpi_call", "missing"), Check("platform module", "not built", repair="module"))))
        self.assertIs(st.action, Action.REPAIR)
        self.assertIn("platform module", st.detail)

    def test_a_missing_package_is_named_with_nothing_to_press(self):
        st = launch_state(LaunchReport(blockers=(Check("acpi_call", "missing", "install it"),)))
        self.assertEqual(st.title, "A required piece is missing")
        self.assertIsNone(st.action)

    def test_otherwise_it_offers_to_start_and_says_what_is_missing(self):
        st = launch_state(LaunchReport(degraded=(Check("keyboard RGB", "absent"),)), polkit=False)
        self.assertIs(st.action, Action.START)
        self.assertIn("keyboard RGB", st.extra)
        self.assertIn("authentication agent", st.extra)

    def test_a_clean_machine_says_only_that_it_is_not_running(self):
        st = launch_state(LaunchReport())
        self.assertEqual(st.title, "HydroControl is not running")
        self.assertIsNone(st.extra)


if __name__ == "__main__":
    unittest.main()
