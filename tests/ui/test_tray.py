# SPDX-License-Identifier: MIT
"""The tray icon (ui/tray): its tooltip and menu from what the daemon
serves, the figures it shows kept per user, and its D-Bus menu."""

import importlib.util
import os
import tempfile
import unittest
from unittest import mock

from ui.tray import prefs, view
from ui.tray.models import CHECKMARK, RADIO, MenuItem, TrayPrefs

CATALOG = [{"id": "cpu_temp", "group": "CPU", "label": "Temp", "needs": ""},
           {"id": "gpu_core", "group": "GPU", "label": "Core", "needs": "gpu"},
           {"id": "battery_pct", "group": "Power", "label": "Battery", "needs": ""}]
LISTING = {"applied": "mine", "power_now": "battery",
           "presets": [{"id": "mine", "name": "🚀 Mine", "base": "beast"},
                       {"id": "beast", "name": "🚀 Beast", "base": "beast", "builtin": True},
                       {"id": "office", "name": "🍃 Office", "base": "office", "builtin": True}],
           "native": [{"id": "beast", "name": "🚀 Beast", "refused_on": ["battery"]},
                      {"id": "office", "name": "🍃 Office", "refused_on": []}],
           "cooling": {"now": "water", "kinds": [{"id": "air", "name": "💨 Air"},
                                                 {"id": "water", "name": "💧 Water"}]}}
CLICKS: list = []
ACT = view.Actions(open_app=lambda: CLICKS.append("open"),
                   set_preset=lambda p: CLICKS.append(p),
                   toggle_stat=lambda s: CLICKS.append(s), quit=lambda: None)


class Tooltip(unittest.TestCase):

    def test_the_running_preset_and_a_line_per_section(self):
        rows = [{"id": "cpu_mhz", "group": "CPU", "label": "Clock", "text": "3240 MHz"},
                {"id": "cpu_temp", "group": "CPU", "label": "Temp", "text": "56 °C"},
                {"id": "battery_left", "group": "Power", "label": "To full", "text": "1:24"}]
        title, body = view.tooltip(LISTING, rows)
        self.assertEqual(title, "HydroControl — 🚀 Mine · 💧 Water")
        self.assertEqual(body, "<b>CPU</b>  Clock 3240 MHz · Temp 56 °C<br/><b>Power</b>  To full 1:24")

    def test_markup_in_a_figure_is_text(self):
        _, body = view.tooltip(LISTING, [{"group": "A&B", "label": "<x>", "text": "1"}])
        self.assertEqual(body, "<b>A&amp;B</b>  &lt;x&gt; 1")

    def test_custom_and_the_daemon_down(self):
        self.assertEqual(view.running({**LISTING, "applied": None}), "Custom · 💧 Water")
        self.assertEqual(view.tooltip(None, None), (f"HydroControl — {view.NOT_RUNNING}", ""))


class Menu(unittest.TestCase):

    def setUp(self):
        CLICKS.clear()
        self.root = view.menu(LISTING, catalog=CATALOG, chosen=["cpu_temp"], act=ACT)

    def entry(self, label: str) -> MenuItem:
        return next(i for i in self.root.children if i.label.startswith(label))

    def test_open_running_set_show(self):
        labels = [i.label for i in self.root.children if not i.separator]
        self.assertEqual(labels, ["Open HydroControl", "Running: 🚀 Mine · 💧 Water",
                                  "Set preset", "Show stats", "Quit the tray icon"])
        self.assertFalse(self.entry("Running").enabled)
        self.entry("Open").run()
        self.assertEqual(CLICKS, ["open"])

    def test_a_submenu_per_mode_the_refused_greyed(self):
        beast, office = self.entry("Set preset").children
        self.assertEqual((beast.label, beast.enabled), ("🚀 Beast — not on battery", False))
        self.assertEqual([(p.label, p.toggle) for p in office.children], [("Default", RADIO)])
        self.assertEqual([(p.label, p.on) for p in beast.children],
                         [("Default", False), ("🚀 Mine", True)])
        office.children[0].run()
        self.assertEqual(CLICKS, ["office"])

    def test_the_figures_live_then_choose(self):
        """Show stats ▸ the chosen figures as they read, not greyed, a
        click doing nothing; then Choose stats."""
        rows = [{"id": "cpu_temp", "group": "CPU", "label": "Temp", "text": "65 °C"},
                {"id": "battery_pct", "group": "Power", "label": "Battery", "text": "57 %"}]
        root = view.menu(LISTING, catalog=CATALOG, chosen=["cpu_temp", "battery_pct"],
                         rows=rows, act=ACT)
        kids = next(i for i in root.children if i.label == "Show stats").children
        self.assertEqual([k.label for k in kids],
                         ["CPU · Temp: 65 °C", "", "Power · Battery: 57 %", "", "Choose stats"])
        self.assertEqual([(k.enabled, k.run, k.toggle) for k in kids[:3:2]], [(True, None, "")] * 2)

    def test_none_chosen_or_none_come_says_so(self):
        for chosen, rows, says in (([], None, view.NONE_CHOSEN), (["cpu_temp"], None, view.WAITING)):
            root = view.menu(LISTING, catalog=CATALOG, chosen=chosen, rows=rows, act=ACT)
            first = next(i for i in root.children if i.label == "Show stats").children[0]
            self.assertEqual((first.label, first.enabled), (says, False))

    def test_a_checkmark_per_figure_sections_apart(self):
        kids = self.entry("Show stats").children[-1].children
        self.assertEqual([k.label for k in kids], ["CPU · Temp", "", "GPU · Core", "", "Power · Battery"])
        self.assertEqual([(k.toggle, k.on) for k in kids if not k.separator],
                         [(CHECKMARK, True), (CHECKMARK, False), (CHECKMARK, False)])
        kids[2].run()
        self.assertEqual(CLICKS, ["gpu_core"])

    def test_dbusmenu_properties(self):
        self.assertEqual(MenuItem(label="a_b", enabled=False).properties(),
                         {"label": "a__b", "enabled": False})
        self.assertEqual(MenuItem(label="x", toggle=RADIO, on=True).properties(),
                         {"label": "x", "enabled": True, "toggle-type": "radio", "toggle-state": 1})
        self.assertEqual(self.entry("Set preset").properties()["children-display"], "submenu")


class Client(unittest.TestCase):
    """A write waits as long as a preset takes, and no answer in time is
    not the service being down."""

    def test_a_write_waits_longer_than_a_read(self):
        from ui.tray import client
        waited = []

        def urlopen(req, timeout):
            waited.append(timeout)
            raise TimeoutError
        with mock.patch.object(client.urllib.request, "urlopen", urlopen):
            c = client.DaemonClient()
            self.assertIsNone(c.get("/api/stats"))           # read as the daemon down
            self.assertEqual(c.post("/api/preset", {"preset": "x"}),
                             {"ok": None, "error": "no answer in 30 s"})
        self.assertEqual(waited, [3.0, 30.0])

    def test_unreachable_is_none(self):
        from ui.tray import client
        refused = client.urllib.error.URLError(ConnectionRefusedError())
        with mock.patch.object(client.urllib.request, "urlopen", side_effect=refused):
            self.assertIsNone(client.DaemonClient().get("/api/stats"))


class Prefs(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": self.tmp,
                                     "XDG_STATE_HOME": os.path.join(self.tmp, "state")}).start()
        self.addCleanup(mock.patch.stopall)
        self.legacy = os.path.join(self.tmp, "hydroc", "tray.json")

    def test_the_default_leaves_the_gpu_asleep(self):
        self.assertEqual(prefs.shown(prefs.load(), CATALOG), ["cpu_temp", "battery_pct"])

    def test_a_choice_kept_in_the_catalogues_order(self):
        p = prefs.toggled(prefs.load(), CATALOG, "gpu_core")
        prefs.save(p)
        self.assertEqual(prefs.shown(prefs.load(), CATALOG), ["cpu_temp", "gpu_core", "battery_pct"])
        p = prefs.toggled(p, CATALOG, "cpu_temp")
        self.assertEqual(prefs.shown(p, CATALOG), ["gpu_core", "battery_pct"])

    def test_kept_in_the_users_store(self):
        prefs.save(TrayPrefs(items=["cpu_temp"]))
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "state", "hydroc", "user.db")))
        self.assertEqual(prefs.load(), TrayPrefs(items=["cpu_temp"]))

    def test_the_old_file_is_taken_in(self):
        os.makedirs(os.path.dirname(self.legacy))
        with open(self.legacy, "w") as f:
            f.write('{"items": ["gpu_core"]}')
        self.assertEqual(prefs.load(), TrayPrefs(items=["gpu_core"]))
        prefs.save(prefs.toggled(prefs.load(), CATALOG, "cpu_temp"))
        self.assertFalse(os.path.exists(self.legacy))
        self.assertEqual(prefs.load(), TrayPrefs(items=["gpu_core", "cpu_temp"]))

    def test_a_bad_file_is_the_default(self):
        os.makedirs(os.path.dirname(self.legacy))
        for bad in ("{", '{"items": [1]}', "[]"):
            with open(self.legacy, "w") as f:
                f.write(bad)
            self.assertEqual(prefs.load(), TrayPrefs())


@unittest.skipUnless(importlib.util.find_spec("gi"), "PyGObject isn't installed")
class DBusMenuLayout(unittest.TestCase):

    def test_numbered_depth_first_with_their_properties(self):
        from ui.tray.dbusmenu import DBusMenu
        bus = mock.Mock()
        menu = DBusMenu(bus, "/MenuBar")
        menu.set(view.menu(LISTING, catalog=CATALOG, chosen=[], act=ACT))
        bus.emit_signal.assert_called_once()
        parent, props, kids = menu.layout(0, -1)
        self.assertEqual(parent, 0)
        first = kids[0].unpack()
        self.assertEqual((first[0], first[1]["label"]), (1, "Open HydroControl"))
        self.assertEqual(menu.layout(0, 0)[2], [])

    def test_the_panel_told_only_when_what_it_shows_changes(self):
        """It rebuilds the menu each time; a submenu caught mid-rebuild
        shows greyed. The figures' refresh changes nothing in the menu."""
        from ui.tray.dbusmenu import DBusMenu
        bus = mock.Mock()
        menu = DBusMenu(bus, "/MenuBar")
        for _ in range(3):
            menu.set(view.menu(LISTING, catalog=CATALOG, chosen=[], act=ACT))
        self.assertEqual(bus.emit_signal.call_count, 1)
        menu.set(view.menu(LISTING, catalog=CATALOG, chosen=["cpu_temp"], act=ACT))
        self.assertEqual(bus.emit_signal.call_count, 2)
        self.assertFalse(menu._show(0))

    def test_a_figure_that_moved_is_a_property_update_not_a_rebuild(self):
        """An open menu's figures change in place; the layout's revision
        holds, so the panel never rebuilds it under the pointer."""
        from ui.tray.dbusmenu import DBusMenu
        bus = mock.Mock()
        menu = DBusMenu(bus, "/MenuBar")
        rows = lambda t: [{"id": "cpu_temp", "group": "CPU", "label": "Temp", "text": t}]
        menu.set(view.menu(LISTING, catalog=CATALOG, chosen=["cpu_temp"], rows=rows("65 °C"), act=ACT))
        revision = menu._revision
        menu.set(view.menu(LISTING, catalog=CATALOG, chosen=["cpu_temp"], rows=rows("66 °C"), act=ACT))
        self.assertEqual(menu._revision, revision)
        signal, payload = bus.emit_signal.call_args.args[3:5]
        updated, removed = payload.unpack()
        self.assertEqual(signal, "ItemsPropertiesUpdated")
        self.assertEqual([(i, p["label"]) for i, p in updated], [(updated[0][0], "CPU · Temp: 66 °C")])
        self.assertEqual(removed, [])

    def test_a_greyed_entry_comes_back_enabled_in_the_layout(self):
        """Plasma, refreshing, sets only the properties sent: `enabled`
        has to be there when it's true again (the service back up)."""
        from ui.tray.dbusmenu import DBusMenu
        menu = DBusMenu(mock.Mock(), "/MenuBar")
        menu.set(view.menu(None, catalog=CATALOG, chosen=[], act=ACT))
        menu.set(view.menu(LISTING, catalog=CATALOG, chosen=[], act=ACT))
        kids = [k.unpack() for k in menu.layout(0, 1)[2]]
        preset = next(props for _i, props, _k in kids if props.get("label") == "Set preset")
        self.assertIs(preset["enabled"], True)

    def test_a_reshaped_menu_comes_under_ids_never_used(self):
        """Plasma makes an entry's submenu once, when it first sees its id,
        and never adds one to an entry it has: Set preset, first shown with
        the service down (no presets under it), stayed without one. So a
        menu whose shape changed comes under new ids, and Plasma makes
        every entry afresh."""
        from ui.tray.dbusmenu import DBusMenu
        menu = DBusMenu(mock.Mock(), "/MenuBar")
        menu.set(view.menu(None, catalog=CATALOG, chosen=[], act=ACT))
        before = set(menu._items)
        menu.set(view.menu(LISTING, catalog=CATALOG, chosen=[], act=ACT))
        self.assertEqual(before & set(menu._items), {0})
        kids = [k.unpack() for k in menu.layout(0, 1)[2]]
        preset = next(props for _i, props, _k in kids if props.get("label") == "Set preset")
        self.assertEqual(preset["children-display"], "submenu")

    def test_an_id_no_longer_there_has_nothing_under_it(self):
        """Not the whole menu, which a panel asking for an old submenu
        would show inside it."""
        from ui.tray.dbusmenu import DBusMenu
        menu = DBusMenu(mock.Mock(), "/MenuBar")
        menu.set(view.menu(None, catalog=CATALOG, chosen=[], act=ACT))
        gone = max(menu._items)
        menu.set(view.menu(LISTING, catalog=CATALOG, chosen=[], act=ACT))
        revision, (parent, props, kids) = menu._answer("GetLayout", (gone, 1, [])).unpack()
        self.assertEqual((parent, props, kids), (gone, {}, []))


if __name__ == "__main__":
    unittest.main()
