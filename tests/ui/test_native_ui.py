# SPDX-License-Identifier: MIT
"""The machine's own modes and the presets built on them, as the UI sees them.

Native modes worked on the hardware and through the API for a day while being
invisible in the app -- reachable only by pressing the physical button or
curling the route. The same gap as the RGB correction flag: a server half and
no client half, which reads as "not implemented" from the only side the owner
looks at.

The modes are the built-in presets now, in one row with the user's: the
mode shown is always the one the hardware reads, never one the UI tracks.
"""

from tests import REPO_ROOT
import os
import unittest

_UI = os.path.join(REPO_ROOT,
                   "ui", "web", "index.html")


def ui():
    with open(_UI, encoding="utf-8") as fh:
        return fh.read()


class UIExposesNativeModesTest(unittest.TestCase):

    def setUp(self):
        self.src = ui()

    def test_a_column_per_mode_with_the_presets_made_from_it(self):
        """The machine's modes head the columns; under each, its default
        and the user's presets made from it, the active one marked."""
        body = self.src[self.src.index("function vPerf"):self.src.index("function tccField")]
        self.assertIn("S.presets.filter(m=>m.builtin)", body)
        self.assertIn("p.base===m.id", body)
        self.assertIn('aria-pressed="${!!p.active}"', body)
        self.assertIn('id="preset"', body)
        self.assertNotIn('id="native"', self.src, "a second row of modes is back")

    def test_a_users_preset_is_named_with_its_modes_icon(self):
        """The name the server gives ("🍃 Quiet gaming"), not the bare
        label, wherever one is shown; the label only to edit."""
        body = self.src[self.src.index("function vPerf"):self.src.index("function tccField")]
        self.assertIn("p.builtin?'Default':p.name", body)
        for shown in ("last.name", "mine.name"):
            self.assertIn(shown, body)
        self.assertNotIn("esc(mine.label)", body)

    def test_only_apply_applies(self):
        """A click on a preset loads it into the window; its apply button,
        and nothing else, puts it in force."""
        i = self.src.index("const preset=$('#preset')")
        body = self.src[i:self.src.index("const pb=$('#presetback')")]
        self.assertEqual(body.count("applyPreset("), 1)
        self.assertIn("applyPreset(ap.dataset.apply)", body)
        self.assertIn("view(row.dataset.view)", body)
        self.assertIn("/api/presets/activate", body)          # the dot

    def test_each_row_says_running_or_offers_apply(self):
        body = self.src[self.src.index("function vPerf"):self.src.index("function tccField")]
        self.assertIn('<span class="run">running</span>', body)
        self.assertIn('class="papply" data-apply=', body)
        self.assertIn('>apply</button>', body)

    def test_a_loaded_preset_is_edited_not_applied(self):
        """With one loaded, the power cards show its settings and a change
        goes to a draft of it, kept from an auto-reload until it's saved
        or discarded."""
        for card in ("function cpuFreqSection", "function cpuPowerSection",
                     "function gpuPowerCard"):
            i = self.src.index(card)
            self.assertIn("viewSettings(", self.src[i:i + 500])
        self.assertEqual(self.src.count("if(!redraft("), 3)      # the sliders
        self.assertIn("S.presetDraft", self.src[self.src.index("function unsaved"):][:200])
        for route in ('id="presetstore"', 'id="presetdiscard"', 'id="presetback"'):
            self.assertIn(route, self.src)

    def test_fan_boost_still_posts_to_the_native_route(self):
        self.assertIn("/api/native", self.src)

    def test_the_api_fields_are_read_into_state(self):
        for field in ("pz.native", "pz.native_active", "pz.current"):
            self.assertIn(field, self.src,
                          f"{field} is served and never read")

    def test_a_preset_shows_the_mode_it_put_in_force(self):
        """A preset is a mode with power on top: the mode shown is what the
        hardware reads after it, not cleared and not guessed."""
        i = self.src.index("presetPost('/api/preset',")
        self.assertIn("S.nativeActive=d.state.native_mode", self.src[i:i + 400])

    def test_the_users_presets_can_be_saved_renamed_and_deleted(self):
        for route in ("/api/presets/save", "/api/presets/rename", "/api/presets/delete"):
            self.assertIn(route, self.src)

    def test_a_preset_can_be_named_for_mains_and_for_battery(self):
        self.assertIn("/api/presets/on-power", self.src)
        self.assertIn("${onPowerCard()}", self.src)
        self.assertIn("data-ddsub", self.src)                 # a submenu per mode

    def test_the_presets_on_power_are_on_the_system_page(self):
        sys_ = self.src[self.src.index("function vSys(){"):]
        batt = self.src[self.src.index("function vBatt(){"):]
        self.assertIn("${onPowerCard()}", sys_[:sys_.index("\n}\n")])
        self.assertNotIn("${onPowerCard()}", batt[:batt.index("\n}\n")])

    def test_the_dock_page_stays_while_it_is_disconnected(self):
        # Listed whenever the dock's link runs; its controls dim, not vanish.
        self.assertIn("NAV.filter(n=>!n.optional||S.lpp.running)", self.src)
        lpp = self.src[self.src.index("function vLpp(){"):]
        self.assertIn("inert", lpp[:lpp.index("\n}\n")])

    def test_save_is_to_the_profile_selected_unless_named(self):
        # The profile the curves came from is remembered through an edit...
        self.assertIn("if(!S.fanDirty)S.fanBase=S.fan.active_profile||S.fanBase;", self.src)
        # Save with no name saves to it; a name makes a new profile.
        self.assertIn("if(typed)return save(typed,true);", self.src)
        self.assertIn("save(p.name,false);", self.src)
        # The machine's own can't take an edit.
        self.assertIn("is the machine's own and can't change", self.src)
        # ...and what saving says outlives the redraw a fan reading makes.
        self.assertIn("S.fanMsg={text:t,bad:!!bad}", self.src)

    def test_a_profile_is_chosen_for_another_cooling(self):
        self.assertIn("'/api/fan/profiles/choose'", self.src)
        self.assertIn("other?chosen===p.name", self.src)

    def test_air_and_water_settings_can_be_viewed(self):
        self.assertIn('id="coolseg"', self.src)
        self.assertIn("variants", self.src)

    def test_custom_says_what_it_is_based_on(self):
        self.assertIn("Custom, based on", self.src)

    def test_fan_profiles_are_offered_and_saved_on_the_fans_page(self):
        body = self.src[self.src.index("function vFans"):self.src.index("function setDuty")]
        self.assertIn("S.fan.profiles", body)
        self.assertIn('id="fanprof"', body)
        for route in ("/api/fan/profiles/save", "/api/fan/profiles/delete"):
            self.assertIn(route, self.src)

    def test_the_dock_has_a_curve_or_the_system_for_fan_and_pump(self):
        body = self.src[self.src.index("function lppCard"):self.src.index("function vLpp")]
        self.assertIn('id="lppmode-${dev}"', body)
        self.assertIn("System", body)
        self.assertIn("Custom", body)
        self.assertIn("hystField(", body)
        self.assertIn("/api/lpp/curves", self.src)
        self.assertNotIn("/api/lpp/set", self.src)
        self.assertNotIn('id="lppfan"', self.src)        # the fixed slider is gone

    def test_the_dock_has_a_fill_routine_and_shows_its_flow(self):
        i = self.src.index("function fillCard")
        body = self.src[i:self.src.index("\n}", i)]
        self.assertIn("l.can_prime", body)
        self.assertIn('id="lppfill"', body)
        self.assertIn('id="lppfillstop"', body)
        self.assertIn("/api/lpp/prime", self.src)
        self.assertIn("${fillCard(l)}", self.src)
        self.assertIn("${flowTag(l)}", self.src)

    def test_the_dock_s_light_is_on_the_lighting_page(self):
        i = self.src.index("function dockLightCard")
        body = self.src[i:self.src.index("\n}", i)]
        self.assertIn("l.light_effects", body)
        self.assertIn("['system','System']", body)
        self.assertIn("['off','Off']", body)
        self.assertIn("own_colors", body)
        self.assertIn("picker('dock'", body)
        self.assertIn("${dockLightCard(S.lpp)}", self.src)
        self.assertIn("/api/lpp/light", self.src)

    def test_a_pump_step_with_a_caution_warns_as_the_curve_reaches_it(self):
        self.assertIn("pump_caution", self.src)
        self.assertIn('id="lppwarn-pump"', self.src)
        i = self.src.index("function lppSet")
        self.assertIn("paintPumpCaution()", self.src[i:self.src.index("\n}", i)])

    def test_a_pump_stopped_too_hot_is_refused_as_it_is_dragged(self):
        self.assertIn("pump_off_max_c:75", self.src)
        self.assertIn('id="lppblock-pump"', self.src)
        i = self.src.index("function paintPumpCaution")
        self.assertIn("ap.disabled=!S.lppDraft.pump||!!why", self.src[i:self.src.index("\n}", i)])

    def test_curves_span_30_to_100_in_whole_degrees(self):
        self.assertIn("TMIN=30,TMAX=100", self.src)
        i = self.src.index("function bindCurve")
        self.assertIn("Math.round(tAt(", self.src[i:i + 400])

    def test_machine_fans_have_hysteresis_and_move_across(self):
        fans = self.src[self.src.index("function vFans"):self.src.index("function setDuty")]
        self.assertIn("hystField('fan-cpu'", fans)
        self.assertIn("hystField('fan-gpu'", fans)
        self.assertIn("setFanTemp(fan,i,t)", self.src)

    def test_presets_dont_touch_the_fans(self):
        """Fan and dock settings are independent of presets: the preset
        bindings send no fan keys."""
        i = self.src.index("const presetPost=")
        j = self.src.index("const fb=$('#fanboost')")
        self.assertNotIn("fan_curve", self.src[i:j])

    def test_the_native_row_reflects_only_the_server_truth(self):
        """nativeActive is assigned from the response or the poll, never
        inferred from which button was clicked."""
        self.assertIn("S.nativeActive=pz.native_active", self.src)

    def test_fan_boost_is_on_the_fans_page_where_the_model_has_it(self):
        """The G2 switches modes but had no measured fan boost: a switch
        that the server silently drops would look like it works."""
        i = self.src.index("function fanBoostCard")
        body = self.src[i:self.src.index("function vFans")]
        self.assertIn("hasCap('fan_boost')", body)
        self.assertIn('id="fanboost"', body)
        fans = self.src[self.src.index("function vFans"):self.src.index("function setDuty")]
        self.assertGreaterEqual(fans.count("fanBoostCard()"), 3,
                                "fan boost missing from a branch of the Fans page")
        perf = self.src[self.src.index("function vPerf"):self.src.index("function tccField")]
        self.assertNotIn("fanboost", perf)

    def test_capabilities_come_from_the_machine(self):
        i = self.src.index("function hasCap")
        self.assertIn("S.status.machine", self.src[i:i + 200])

    def test_power_and_fan_controls_have_a_system_switch(self):
        """Each group is the system's until switched off, so other software
        can drive it; the UI sends the switch with the values."""
        for key in ("cpu_power_system", "gpu_power_system", "cpu_freq_system",
                    "fan_curve_system"):
            self.assertIn(key + ":true", self.src)
            self.assertIn(key + ":false", self.src)

    def test_the_cpu_is_one_card_with_frequencies_and_power(self):
        """Each section has its own switch, on to override the system,
        and is there only where the machine has it."""
        i = self.src.index("function cpuCard")
        card = self.src[i:i + 600]
        for part in ("cpuFreqSection(", "cpuPowerSection(", "f.supported", "w.supported"):
            self.assertIn(part, card)
        for sw in ("overrideSwitch('cpufreqsys',!sys", "overrideSwitch('cpusys',!sys",
                   "overrideSwitch('gpusys',!sys"):
            self.assertIn(sw, self.src)
        self.assertNotIn("systemSwitch", self.src)

    def test_a_presets_range_is_saved_with_it(self):
        i = self.src.index("const viewBody")
        body = self.src[i:i + 900]
        self.assertIn("cpu_freq_mhz:vs.freq_system?null:vs.cpu_freq_mhz", body)   # shown
        self.assertIn("cpu_freq_mhz:s.cpu_freq_mhz??null", body)                 # the others

    def test_the_g1s_cards_need_their_capabilities(self):
        for cap in ("custom_profile", "tcc_offset"):
            self.assertIn(f"hasCap('{cap}')", self.src)

    def test_a_partly_writable_model_gets_no_blanket_banner(self):
        """A banner once said only the G2's modes were written, after its
        power, boost and fan curves were too. A control the machine
        doesn't write says so where it is; the read-only one stays."""
        self.assertIn("md.ec_writes==='none'", self.src)
        self.assertNotIn("Array.isArray(md.ec_writes)", self.src)
        self.assertNotIn("only the machine's own modes are written", self.src)

    def test_the_stale_claim_about_the_ec_is_gone(self):
        """The card used to say the EC has no performance modes of its own.
        It has three, it holds limits and fan curves for each, and that line
        sat directly above the row that now applies them."""
        self.assertNotIn("The EC has no performance modes of its own",
                         self.src)

    def test_the_button_has_no_setting_of_its_own(self):
        """It steps through every preset; choosing between that and the
        modes alone made no sense once the modes were presets."""
        self.assertNotIn('id="bcycle"', self.src)
        self.assertNotIn("/api/button-cycle", self.src)

    def test_the_preset_in_force_is_beside_the_name(self):
        i = self.src.index("function renderTitlebar")
        body = self.src[i:i + 400]
        self.assertIn("running)", body)
        self.assertIn("document.title", body)
        self.assertIn('id="tbRunning"', self.src)

    def test_a_press_elsewhere_reaches_an_open_window(self):
        i = self.src.index("async function poll")
        self.assertIn("t.preset_seq", self.src[i:i + 600])


if __name__ == "__main__":
    unittest.main()
