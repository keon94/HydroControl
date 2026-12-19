# SPDX-License-Identifier: MIT
"""What the page says and wires, where a measurement or a promise rests on
it: the words on the battery's cards, the fields a request carries, the
figures the page and the daemon must agree on.

The page's computations are tested by vitest beside them (web/src); these
are the checks that belong to the text itself. They were made against the
old one-file page and moved here with it.
"""

import re
import unittest

from engine.support import logs
from tests.ui.web_src import read, sources


class ChargeThresholdWording(unittest.TestCase):
    """A bare percentage slider would be a lie: measuring found the number
    set is not where charging stops."""

    def setUp(self):
        self.card = read("battery/ThresholdCard.svelte")

    def test_it_is_hidden_where_the_system_exposes_none(self):
        self.assertIn("threshold === null", self.card)
        self.assertIn("does not expose a charge threshold", self.card)

    def test_it_says_high_settings_do_nothing(self):
        self.assertIn("it does nothing", self.card)
        self.assertIn("4.175 V", self.card, "the voltage ceiling is why")

    def test_it_warns_the_number_will_not_match(self):
        self.assertIn("<em>not</em> match", self.card)

    def test_it_explains_the_climb_after_termination(self):
        """A user who sets 60, sees charging stop, and then watches the
        percentage keep rising will otherwise conclude it failed."""
        self.assertIn("current reaches zero", self.card)

    def test_it_records_the_measurement_rather_than_asserting(self):
        self.assertIn("set to 60", self.card)
        self.assertIn("3.93 V", self.card)


class CoulombWording(unittest.TestCase):

    def test_the_card_shows_both_numbers(self):
        card = read("battery/FiguresCards.svelte")
        self.assertIn("coulomb_measured_mah", card)
        self.assertIn("coulomb_claimed_mah", card)
        self.assertIn("ratioOff(ratio)", card)

    def test_the_banner_says_what_is_happening_in_plain_words(self):
        self.assertIn("The battery is not charging.", read("battery/battery.ts"))

    def test_the_stale_claim_that_nothing_limits_charging_is_gone(self):
        """It said no mode was observed to limit charging. The threshold
        does, at settings below the voltage ceiling."""
        self.assertNotIn("no mode was observed to limit", sources())


class KeyboardColourCorrection(unittest.TestCase):

    def test_the_per_key_request_carries_correct(self):
        page = read("lighting/lighting.svelte.ts")
        self.assertRegex(page, r"body: \{[^}]*\bcorrect\b")

    def test_the_switch_says_what_it_corrects(self):
        self.assertIn("white and orange only", read("lighting/KeyboardSwitches.svelte"))


class OverviewGraphs(unittest.TestCase):
    """Each figure the daemon keeps a history of has a graph to show it."""

    FIGURES = {"package_w", "cpu_mhz", "cpu_load_pct", "cpu_temp_c",
               "gpu_power_w", "gpu_core_mhz", "gpu_mem_mhz", "gpu_load_pct"}

    def test_every_figure_asked_for_has_a_graph(self):
        consts = read("lib/consts.ts")
        block = consts[consts.index("export const GRAPHS"):]
        block = block[:block.index("];")]
        self.assertEqual(set(re.findall(r'key: "(\w+)"', block)), self.FIGURES)

    def test_the_gpu_is_asked_for_only_while_a_graph_of_it_shows(self):
        app = read("App.svelte")
        self.assertIn('section === "overview" && GRAPHS.some((g) => g.gpu', app)


class LogPane(unittest.TestCase):

    def test_the_pane_keeps_what_the_server_keeps(self):
        m = re.search(r"export const LOG_MAX = (\d+);", read("lib/consts.ts"))
        self.assertIsNotNone(m)
        self.assertEqual(int(m.group(1)), logs.RECENT_LINES)

    def test_the_token_never_goes_in_the_url(self):
        feed = read("shell/logs.svelte.ts")
        self.assertNotRegex(feed, r"[?&](t|token)=")


class NoMachineInThePage(unittest.TestCase):
    """The machine's controls, labels and ranges come from the daemon: no
    one machine's registers in the page, and no claim it outgrew."""

    def test_no_machines_registers_are_named(self):
        src = sources()
        for name in ("cpu_pl1", "custom_profile", "cpu_tcc_offset", "cpu_tjmax"):
            self.assertNotIn(name, src)

    def test_the_stale_claims_are_gone(self):
        src = sources()
        for claim in ("The EC has no performance modes of its own",
                      "only the machine's own modes are written", "/api/button-cycle"):
            self.assertNotIn(claim, src)


class PresetInForce(unittest.TestCase):

    def test_it_is_beside_the_name_and_in_the_windows_title(self):
        bar = read("shell/TitleBar.svelte")
        self.assertIn("<title>", bar)
        self.assertIn("running)", bar)

    def test_a_press_elsewhere_reaches_an_open_window(self):
        """The daemon says the performance changed; the presets are read again."""
        self.assertIn('onChanged(["performance"], () => { void this.#loadPresets(); })',
                      read("lib/daemon.svelte.ts"))


class ReloadOverAnEdit(unittest.TestCase):
    """A window open across an update reloads onto the new page, but not
    over an edit: a banner offers it meanwhile."""

    def test_a_page_with_edits_holds_it(self):
        self.assertIn("holdReload(", read("lib/daemon.svelte.ts"))
        self.assertIn("daemon.stale && !daemon.unsaved", read("shell/Banners.svelte"))

    def test_a_banner_offers_it_meanwhile(self):
        self.assertIn("Reload now", read("shell/Banners.svelte"))


if __name__ == "__main__":
    unittest.main()
