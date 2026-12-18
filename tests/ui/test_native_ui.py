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
import re
import unittest

_UI = os.path.join(REPO_ROOT,
                   "web", "legacy", "index.html")


def ui():
    with open(_UI, encoding="utf-8") as fh:
        return fh.read()


class UIExposesNativeModesTest(unittest.TestCase):

    def setUp(self):
        self.src = ui()

    def test_a_column_per_mode_with_the_presets_made_from_it(self):
        """The machine's modes head the columns; under each, its default
        and the user's presets made from it, the active one marked."""
        body = self.src[self.src.index("function presetsCard"):self.src.index("// The dock's fan and pump go by dock profile")]
        self.assertIn("S.presets.filter(m=>m.builtin)", body)
        self.assertIn("p.base===m.id", body)
        self.assertIn('aria-pressed="${!!p.active}"', body)
        self.assertIn('id="preset"', body)
        self.assertNotIn('id="native"', self.src, "a second row of modes is back")

    def test_a_users_preset_is_named_with_its_modes_icon(self):
        """The name the server gives ("🍃 Quiet gaming"), not the bare
        label, wherever one is shown; the label only to edit."""
        body = self.src[self.src.index("function presetsCard"):self.src.index("// The dock's fan and pump go by dock profile")]
        self.assertIn("p.builtin?'Default':p.name", body)
        menu = self.src[self.src.index("function presetMenu"):self.src.index("async function namedPreset")]
        self.assertIn("Rename “${p.name}”", menu)
        self.assertIn("value:p.label", menu)                  # the label only to edit

    def test_only_apply_applies(self):
        """A click on a preset, the running one too, picks it to show;
        Apply in the bar, and nothing else, puts it in force."""
        body = self.src[self.src.index("function bindPresets"):]
        body = body[:body.index("\n}\n")]
        self.assertIn("selectPreset(row.dataset.view)", body)
        self.assertIn("bindPerfBar()", body)
        self.assertIn("apply:applyShown", self.src[self.src.index("function bindPerfBar"):][:200])
        self.assertNotIn("applyPresetId(", body)
        self.assertEqual(self.src.count("applyPresetId("), 2)   # defined, and Apply's
        self.assertIn("activatePreset(dot.dataset.activate)", body)   # the dot

    def test_each_row_says_running_and_has_no_apply_of_its_own(self):
        body = self.src[self.src.index("function presetsCard"):self.src.index("// The dock's fan and pump go by dock profile")]
        self.assertIn('<span class="run">running</span>', body)
        self.assertNotIn("data-apply", self.src)

    def test_every_change_is_a_draft_of_the_preset_shown(self):
        """The power cards show the preset picked, else the one running,
        else what's in force; a change goes to a draft of it, never to the
        machine, kept from an auto-reload until it's undone, saved or
        applied."""
        for card in ("function cpuCard", "function gpuPresetCard"):
            i = self.src.index(card)
            self.assertIn("shown()", self.src[i:i + 500])
        cards = self.src[self.src.index("function bindPowerCards"):self.src.index("function presetReply")]
        # four switches, four sliders, a choice, and a tool's +, −,
        # name and first key
        self.assertEqual(cards.count("redraft({"), 13)
        self.assertNotIn("applySettings(", cards)
        self.assertIn("S.presetDraft", self.src[self.src.index("function unsaved"):][:200])

    def test_cpu_and_gpu_cards_open_with_their_tools(self):
        """Each card's first section is Run tools: + adds one, each a choice
        of the tools the app lists and a line of arguments that survives the
        auto-reload, with − beside it to remove it. They're saved with the
        preset and sent with a draft applied. No free shell anywhere."""
        for card, key in (("function cpuCard", "cpu_tools"), ("function gpuPresetCard", "gpu_tools")):
            body = self.src[self.src.index(card):][:600]
            first = body.index("${toolSection('" + key)
            self.assertTrue(all(first < body.index(s) for s in ("Section(f.spec", "gpuPowerSection(")
                                if s in body), body)
        sec = self.src[self.src.index("function toolSection"):][:1400]
        self.assertIn("Run tools", sec)
        self.assertIn('id="${k}-add"', sec)
        self.assertIn(">+</button>", sec)
        self.assertIn("if(!names.length&&!list.length)return '';", sec)
        self.assertNotIn('class="sw"', sec)
        row = self.src[self.src.index("function toolRow"):][:1400]
        self.assertIn("<select", row)
        self.assertLess(row.index('id="${k}-args-${i}"'), row.index("${toolError(k,t,i)}"))
        self.assertLess(row.index("${toolError(k,t,i)}"), row.index("data-toolrm"))
        self.assertIn(">−</button>", row)
        self.assertIn("data-keep", row)
        self.assertNotIn("<textarea", self.src)
        bind = self.src[self.src.index("function bindTool"):][:1400]
        self.assertIn("[...list(),{name:toolNames(k)[0],args:''}]", bind)
        self.assertIn("list().filter((_,i)=>i!==+b.dataset.i)", bind)
        save = self.src[self.src.index("async function saveShown"):][:700]
        self.assertIn("cpu_tools:toolsOf(vs,'cpu_tools')", save)
        self.assertIn("out[k+'_system']=t==null", self.src[self.src.index("function settingsOf"):][:900])
        # The list the toolkit draws for the choice is dark, its text light.
        self.assertIn(".toolrow select{color-scheme:dark;color:var(--fg)}", self.src)
        self.assertIn(".toolrow option{background:var(--surface-2);color:var(--fg)}", self.src)

    def test_a_tool_that_failed_shows_a_red_mark_saying_why(self):
        """Beside its arguments, while it's a tool that failed last, with
        those arguments: hovered, what the program said. That comes from a
        GET that needs the token, as it's what a program run as root printed."""
        self.assertIn("api('/api/tools/runs',{headers:{'X-HydroControl-Token':TOKEN}})", self.src)
        fn = self.src[self.src.index("function toolError"):][:600]
        self.assertIn("find(r=>!r.ok&&r.name===t.name&&(r.args||'').trim()===args)", fn)
        self.assertIn('class="toolerr"', fn)
        self.assertIn('title="${esc(r.said)}"', fn)
        self.assertIn("background:var(--danger)", self.src[self.src.index(".toolerr{"):][:300])

    def test_undo_save_and_apply_are_in_a_bar_at_the_foot(self):
        bar = self.src[self.src.index("function actionBar"):self.src.index("function bindActionBar")]
        for act in ("'undo','Undo'", "'save','Save'", "b('apply',apply.label||'Apply'",
                    "ACT_ICON[act]"):
            self.assertIn(act, bar)
        self.assertIn(".actbar{position:sticky;bottom:", self.src)
        perf = self.src[self.src.index("function vPerf"):self.src.index("// The dock's fan and pump go by dock profile")]
        self.assertEqual(perf.count("${perfBar()}"), 2)         # with modes, and without

    def test_apply_now_says_what_replaces_it(self):
        """On Performance alone: in force now, until an event set to put a
        preset in force does; the reason it can't be used comes first."""
        bar = self.src[self.src.index("function perfBar"):self.src.index("function vPerf")]
        self.assertIn("{label:'Apply now',tip:overriddenBy()}", bar)
        for event in ("ac:'plugging in the power brick'", "usbc:'plugging in USB-C'",
                      "battery:'unplugging'", "the performance button steps to the next mode",
                      "Nothing is set to replace them"):
            self.assertIn(event, bar)
        self.assertIn("const t=[why[act],tip].filter(Boolean)", self.src)
        self.assertEqual(self.src.count("'Apply now'"), 1)

    def test_save_goes_only_into_the_users_own(self):
        bar = self.src[self.src.index("function perfBar"):]
        bar = bar[:bar.index("\n}\n")]
        self.assertIn("is the machine's own and can't change", bar)
        save = self.src[self.src.index("async function saveShown"):self.src.index("function presetMenu")]
        self.assertIn("p.builtin", save)

    def test_a_right_click_adds_renames_and_deletes(self):
        """Presets are added from the menu, before any setting is changed,
        to the mode clicked; rename and delete are for the user's own."""
        menu = self.src[self.src.index("function presetMenu"):self.src.index("async function namedPreset")]
        self.assertIn("op:'add',base:mode", menu)
        self.assertIn("if(p&&!p.builtin)", menu)
        self.assertIn("confirm:", menu)                         # delete takes two clicks
        add = self.src[self.src.index("async function namedPreset"):self.src.index("async function deletePreset")]
        self.assertIn("postJSON('/api/presets/save',{name,base:n.base})", add)
        self.assertIn("S.presetView=d.id", add)                 # then shown, to change
        binds = self.src[self.src.index("function bindPresets"):]
        self.assertIn("oncontextmenu", binds[:binds.index("\n}\n")])
        self.assertIn("isMenuKey(e)", binds[:binds.index("\n}\n")])   # and from the keyboard

    def test_fan_boost_still_posts_to_the_native_route(self):
        self.assertIn("/api/native", self.src)

    def test_the_api_fields_are_read_into_state(self):
        for field in ("pz.native", "pz.native_active", "pz.current"):
            self.assertIn(field, self.src,
                          f"{field} is served and never read")

    def test_a_preset_shows_the_mode_it_put_in_force(self):
        """A preset is a mode with power on top: the mode shown is what the
        hardware reads after it, not cleared and not guessed."""
        i = self.src.index("postJSON('/api/preset',")
        self.assertIn("S.nativeActive=d.state.native_mode", self.src[i:i + 400])

    def test_the_users_presets_can_be_saved_renamed_and_deleted(self):
        for route in ("/api/presets/save", "/api/presets/rename", "/api/presets/delete"):
            self.assertIn(route, self.src)

    def test_a_preset_can_be_named_for_mains_and_for_battery(self):
        self.assertIn("/api/presets/on-power", self.src)
        self.assertIn("${onPowerCard()}", self.src)
        self.assertIn("data-ddsub", self.src)                 # a submenu per mode

    def test_usb_c_is_a_source_of_its_own(self):
        self.assertIn("const POWER_SOURCES={ac:'AC',usbc:'USB-C',battery:'Battery'}", self.src)
        self.assertIn("Object.entries(POWER_SOURCES).map(([src,name])=>dd(src,name))", self.src)

    def test_a_mode_the_firmware_refuses_on_the_power_now_cant_be_applied(self):
        refusal = self.src[self.src.index("function modeRefusal("):]
        self.assertIn("(S.tel||{}).power_source", refusal[:120])
        self.assertIn("m.refused_on", refusal[:300])
        bar = self.src[self.src.index("function perfBar(){"):self.src.index("function vPerf(){")]
        self.assertIn(":modeRefusal(vs.base)?modeRefusal(vs.base)", bar)   # Apply, with why
        menu = self.src[self.src.index("function onPowerCard"):]
        self.assertIn("no=modeRefusal(b.id,src)", menu[:2500])
        self.assertIn('disabled title="${esc(no)}"', menu[:2500])
        changed = self.src[self.src.index("function changed(topics)"):][:200]
        self.assertIn("'battery'", changed)                        # re-drawn on unplug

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

    def test_a_fan_edit_is_a_draft_of_the_profile_shown(self):
        """Curves are dragged into a draft of the profile picked (pinned at
        the first edit, so it stays shown when it goes in force), never
        into what's in force; the trio of edits all go through it."""
        self.assertIn("S.fanPick=s.name;", self.src[self.src.index("function fanEditable"):][:300])
        for f in ("function setDuty", "function setFanTemp", "function setFanHyst"):
            i = self.src.index(f)
            self.assertIn("fanEditable()[fan]", self.src[i:i + 200])
        self.assertNotIn("fanMark", self.src)

    def test_fan_profiles_use_the_bar_and_the_menu(self):
        binds = self.src[self.src.index("function bindFans"):]
        binds = binds[:binds.index("\n}\n")]
        self.assertIn("bindActionBar('fanbar',", binds)
        self.assertIn("showFan(b.dataset.v)", binds)            # a click only picks
        self.assertNotIn("applyFanProfile(", self.src)
        self.assertIn("fanMenu(b.dataset.v)", binds)
        menu = self.src[self.src.index("function fanMenu"):self.src.index("function fanAddCurves")]
        for route in ("op:'add'", "op:'rename'", "deleteFan(p)", "if(!p.builtin)"):
            self.assertIn(route, menu)
        self.assertIn("'/api/fan/profiles/rename'", self.src)
        for gone in ('id="fansave"', 'id="fanapply"', 'id="fanname"', 'id="fandelete"'):
            self.assertNotIn(gone, self.src)

    def test_system_is_a_fan_profile_shown_read_only(self):
        """System is first among the profiles, picked when the fans are
        the system's; its charts have no curve (the firmware's can't be
        read), no floor, no drag, no hysteresis, and nothing to save. It
        stays out of fanList, which the presets' choices are drawn from."""
        card = self.src[self.src.index("function fanProfilesCard"):self.src.index("function fanBar")]
        self.assertIn('data-v="${FAN_SYS}"', card)
        sel = self.src[self.src.index("function fanSel"):self.src.index("function fanCurves")]
        self.assertIn("fanSystemIn(view)?FAN_SYS:null", sel)
        self.assertIn("if(sel===FAN_SYS)return {name:FAN_SYS,system:true,cpu:[],gpu:[]};", sel)
        spec = self.src[self.src.index("function fanSpec"):self.src.index("function curveChart")]
        self.assertIn("floor:sys?0:", spec)
        self.assertIn("readonly:sys||!!s.builtin", spec)
        self.assertIn("sys?!fanSystemLive():fanOther()", spec)  # the ring: the firmware's only
        self.assertIn("class=\"curvechart${sp.readonly?' ro':''}\"", self.src)
        binds = self.src[self.src.index("function bindFans"):]
        binds = binds[:binds.index("\n}\n")]
        self.assertLess(binds.index("if(!S.fan)return;"),         # not before they're read
                        binds.index("fanShown()"))
        self.assertLess(binds.index("if(fs.system||fs.builtin)return;"),
                        binds.index("bindCurve("))               # no drag, no hysteresis
        bar = self.src[self.src.index("function fanBar"):self.src.index("function fanChartCards")]
        self.assertIn("if(fanSel()===FAN_SYS)return actionBar(", bar)
        self.assertNotIn("FAN_SYS", self.src[self.src.index("function fanList"):][:200])

    def test_the_machines_own_fan_profiles_are_shown_read_only(self):
        """Quiet and Cool (the machine's own) show their curves, but can't
        be dragged and have no hysteresis slider: what it is, as text."""
        cards = self.src[self.src.index("function fanChartCards"):]
        cards = cards[:cards.index("\n}\n")]
        self.assertIn("fixed=ro||!!s.builtin", cards)
        self.assertIn("fixed?fanBuiltinNote(s,fan):hystField(", cards)
        self.assertIn("${fixed?'':': drag a point either way'}", cards)

    def test_the_docks_own_profile_is_shown_read_only(self):
        """System, the dock's own: no System/Custom switch to press, no
        drag, no hysteresis; a tag says which it is."""
        card = self.src[self.src.index("function lppCard"):self.src.index("function dockProfilesCard")]
        self.assertIn("${s.builtin?`<span class=\"tag\"", card)
        self.assertIn("readonly:!!dockShown().builtin", self.src[self.src.index("function lppSpec"):][:400])
        binds = self.src[self.src.index("function bindDock"):]
        binds = binds[:binds.index("\n}\n")]
        self.assertLess(binds.index("if(dockShown().builtin)return;"), binds.index("bindCurve("))

    def test_charging_modes_only_where_the_machine_offers_them(self):
        # A machine may withhold them (the G2's all charge to full): then
        # the page says why instead of showing buttons that do nothing.
        card = self.src[self.src.index("function chargeModeCard(){"):][:400]
        self.assertIn("if(!hasCap('charge_modes'))return", card)
        self.assertIn(".unavailable||{}).charge_modes", card)
        self.assertIn("${chargeModeCard()}", self.src)
        self.assertIn("${hasCap('charge_modes')?`<div class=\"row\"><span class=\"lbl\">Charging",
                      self.src)

    def test_built_in_profiles_look_apart_from_the_users(self):
        """In both pickers, a built-in is marked .builtin: blue with a
        dashed edge (not colour alone), and a tooltip says it's read-only."""
        rule = self.src.index(".seg button.builtin,")
        self.assertIn("outline:1px dashed", self.src[rule:][:200])
        # After the selected state, or picking one turns it the user's green.
        self.assertLess(self.src.index('.seg.wrap button[aria-pressed="true"],'), rule)
        fans = self.src[self.src.index("function fanProfilesCard"):self.src.index("function fanBar")]
        docks = self.src[self.src.index("function dockProfilesCard"):self.src.index("function dockBar")]
        self.assertIn('data-v="${FAN_SYS}" class="builtin"', fans)
        for card in (fans, docks):
            self.assertIn('${p.builtin?` class="builtin" title="${BUILTIN_TIP}"`:\'\'}', card)

    def test_fan_save_goes_only_into_the_users_own(self):
        bar = self.src[self.src.index("function fanBar"):self.src.index("function fanChartCards")]
        self.assertIn("is the machine's own and can't change", bar)
        save = self.src[self.src.index("async function saveFanShown"):self.src.index("function fanMenu")]
        self.assertIn("cooling:d0.cooling", save)               # for the cooling shown
        self.assertIn("d.live", save)                           # the one in force, written
        # What saving says outlives the redraw a fan reading makes.
        self.assertIn("S.fanMsg={text:t,bad:!!bad}", self.src)

    def test_the_fans_page_saves_and_the_preset_puts_in_force(self):
        """No Apply and no choosing on the Fans page: the preset in force
        names the profile; the page shows each cooling's own profiles and
        the way back to the one in force."""
        for gone in ("'/api/fan/profiles/apply'", "'/api/fan/profiles/choose'", "S.fan.chosen"):
            self.assertNotIn(gone, self.src)
        bar = self.src[self.src.index("function fanBar"):self.src.index("function fanChartCards")]
        self.assertNotIn("apply:", bar)
        self.assertIn("S.fan.by_cooling", self.src)
        self.assertIn('id="fanshow"', self.src)
        i = self.src.index("function actionBar")
        self.assertIn("if(!(act in why))return '';", self.src[i:i + 200])   # a bar without Apply

    def test_air_and_water_settings_can_be_viewed(self):
        self.assertIn('id="coolseg"', self.src)
        save = self.src[self.src.index("async function saveShown"):self.src.index("function presetMenu")]
        self.assertIn("cooling:coolView()", save)               # saved for the cooling shown

    def test_custom_says_what_it_is_based_on(self):
        self.assertIn("Custom, based on", self.src)

    def test_fan_profiles_are_offered_and_saved_on_the_fans_page(self):
        body = self.src[self.src.index("function vFans"):self.src.index("function setDuty")]
        self.assertIn("fanList(view)", body)
        self.assertIn('id="fanprof"', body)
        for route in ("/api/fan/profiles/save", "/api/fan/profiles/delete"):
            self.assertIn(route, self.src)

    def test_the_dock_has_a_curve_or_the_system_for_fan_and_pump(self):
        body = self.src[self.src.index("function lppCard"):self.src.index("function vLpp")]
        self.assertIn('id="lppmode-${dev}"', body)
        self.assertIn("System", body)
        self.assertIn("Custom", body)
        self.assertIn("hystField(", body)
        self.assertNotIn("/api/lpp/curves", self.src)          # by profile now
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
        self.assertIn('#dockbar [data-act="save"]', self.src[i:self.src.index("\n}", i)])
        bar = self.src[self.src.index("function dockBar"):self.src.index("function vLpp")]
        self.assertIn("pumpBlock(s.pump)", bar)

    def test_curves_span_30_to_100_in_whole_degrees(self):
        self.assertIn("TMIN=30,TMAX=100", self.src)
        i = self.src.index("function bindCurve")
        self.assertIn("Math.round(tAt(", self.src[i:i + 400])

    def test_machine_fans_have_hysteresis_and_move_across(self):
        fans = self.src[self.src.index("function vFans"):self.src.index("function setDuty")]
        self.assertIn("hystField('fan-'+fan,fanHyst(fan),1,15)", fans)
        self.assertIn("${hyst('cpu')}", fans)
        self.assertIn("${hyst('gpu')}", fans)
        self.assertIn("setFanTemp(fan,i,t)", self.src)

    def test_presets_name_the_fan_and_dock_profiles(self):
        """A preset names its fan and dock profiles, saved with it; the
        fans and the dock follow a saved preset only, so a draft's Apply
        sends no fan keys and waits for a Save when they changed."""
        save = self.src[self.src.index("async function saveShown"):self.src.index("function presetMenu")]
        self.assertIn("fan_profile:vs.fan_profile,dock_profile:vs.dock_profile", save)
        self.assertIn("${coolingCard()}", self.src)
        for id_ in ('id="${id}"', "'choosefan'", "'choosedock'", "'openfan'", "'opendock'"):
            self.assertIn(id_, self.src)
        i = self.src.index("function settingsOf")
        j = self.src.index("function cpuCard")
        self.assertNotIn("fan_curve", self.src[i:j])
        bar = self.src[self.src.index("function perfBar"):self.src.index("function vPerf")]
        self.assertIn("choicesEdited()?'Save first", bar)

    def test_dock_profiles_are_made_on_the_dock_page(self):
        lpp = self.src[self.src.index("function dockProfilesCard"):self.src.index("// ── battery lighting")]
        for route in ("/api/lpp/profiles/save", "/api/lpp/profiles/rename",
                      "/api/lpp/profiles/delete"):
            self.assertIn(route, lpp)
        self.assertIn("bindActionBar('dockbar',", lpp)
        self.assertIn('id="dockshow"', lpp)
        self.assertNotIn("apply:", lpp[lpp.index("function dockBar"):lpp.index("function vLpp")])
        self.assertIn("api('/api/lpp/profiles')", self.src)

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
        perf = self.src[self.src.index("function vPerf"):self.src.index("// The dock's fan and pump go by dock profile")]
        self.assertNotIn("fanboost", perf)

    def test_capabilities_come_from_the_machine(self):
        i = self.src.index("function hasCap")
        self.assertIn("S.status.machine", self.src[i:i + 200])

    def test_power_and_fan_controls_have_a_system_switch(self):
        """Each group is the system's until switched off, so other software
        can drive it; the UI sends the switch with the values. The fans go
        by the preset's fan profile, the system's when it names none."""
        self.assertNotIn("fan_curve_system:", self.src)
        self.assertIn("{v:'',l:'System'}", self.src)
        put = self.src[self.src.index("function settingsOf"):self.src.index("function cpuCard")]
        self.assertIn("out[sw]=sys;if(!sys)out[k]=v;", put)
        for key in ("cpu_power_system", "gpu_power_system", "cpu_freq_system",
                    "cpu_temp_limit_system"):
            self.assertIn(f"'{key}'", put)

    def test_the_cpu_is_one_card_with_frequencies_power_and_temperature(self):
        """Each section has its own switch, on to override the system,
        and is there only where the machine has it."""
        i = self.src.index("function cpuCard")
        card = self.src[i:i + 800]
        for part in ("has(f)?cpuFreqSection(", "has(w)?cpuPowerSection(",
                     "has(t)?cpuTempSection(", "g&&g.supported"):
            self.assertIn(part, card)
        for sw in ("overrideSwitch('cpufreqsys',!sys", "overrideSwitch('cpusys',!sys",
                   "overrideSwitch('cputempsys',!sys", "overrideSwitch('gpusys',!sys"):
            self.assertIn(sw, self.src)
        self.assertNotIn("systemSwitch", self.src)

    def test_the_machines_own_presets_cant_be_overridden(self):
        """A built-in preset's switches, sliders and tools are read-only:
        it holds what config/ gives its mode, and nothing else."""
        for sw in ("cpufreqsys", "cpusys", "cputempsys", "gpusys"):
            self.assertIn(f"overrideSwitch('{sw}',!sys,'Override',fixed)", self.src)
        self.assertIn("${fixed?' disabled':''}", self.src)
        self.assertEqual(self.src.count("${sys||fixed?'disabled':''}"), 4)
        self.assertIn("presetFixed()||!names.length", self.src)

    def test_cpu_sliders_left_to_the_system_start_at_the_modes_own(self):
        self.assertIn("want[l.id]??start[l.id]??l.max_w", self.src)
        self.assertIn("const start=baseCpuPower(vs.base)", self.src)

    def test_a_presets_range_is_saved_with_it(self):
        save = self.src[self.src.index("async function saveShown"):self.src.index("function presetMenu")]
        self.assertIn("cpu_freq_mhz:vs.freq_system?null:vs.cpu_freq_mhz", save)
        self.assertIn("freq_system:s.cpu_freq_mhz==null", self.src)       # read back

    def test_no_slider_writes_its_own_value_while_moved(self):
        """WebKit, the app's engine, takes a value set from script as the
        one a change is measured from: a slider that rewrites its own value
        on input fires no change on release, so its draft is never made
        and the next refresh puts it back. The frequency range did."""
        for m in re.finditer(r"(\w+)\.oninput=\(\)=>\{", self.src):
            body = self.src[m.end():self.src.index("};", m.end())]
            self.assertNotRegex(body, rf"(?<![\w.]){m.group(1)}\.value=",
                                f"{m.group(1)}.oninput writes its own value")
        self.assertIn("snapFreq(r)", self.src)

    def test_no_machine_is_named_in_the_cpu_card(self):
        """The CPU's limits and temperature limit come from /api/power: the
        machine's labels and ranges, never one machine's registers."""
        for g1 in ("cpu_pl1", "custom_profile", "cpu_tcc_offset", "cpu_tjmax"):
            self.assertNotIn(g1, self.src)
        self.assertIn("cpuTempSection(t.spec", self.src)
        self.assertIn("esc(spec.label)", self.src)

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
        """The daemon says the performance changed; the state is read again."""
        i = self.src.index("function changed(topics)")
        self.assertIn("['system','performance','dock','battery'].some(", self.src[i:i + 200])
        self.assertIn("refreshState()", self.src[i:i + 200])


if __name__ == "__main__":
    unittest.main()
