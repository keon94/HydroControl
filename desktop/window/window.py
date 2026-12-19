# SPDX-License-Identifier: MIT
"""The window: the daemon's page while it is up, the status page while not.

Whether the daemon is up is the event stream's to say (desktop/stream): its
first event means up, a break means down, and while down it is tried again
every RETRY_MS. Nothing slow runs on the UI thread -- the health check goes to
a worker, pkexec and systemd are asked asynchronously -- so the window stays
live behind a password prompt or a rebuild.
"""

from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor

from gi.repository import GLib, Gtk, WebKit

from desktop.consts_shell import URL
from desktop.stream.feed import EventFeed
from desktop.window import privilege
from desktop.window.launch import describe_launch, launch_state
from desktop.window.models import Action, LaunchReport, LaunchState, Outcome
from desktop.window.palette import Palette
from desktop.window.service import explain_failure, look_up_unit
from desktop.window.status import StatusPage
from desktop.window.view import app_url, make_view

TITLE = "OpenChassis"
EVENTS = URL + "api/events"
RETRY_MS = 1000                             # the daemon down: how soon to look again
START_WAIT_S = 20                           # asked to start: how long before saying it didn't
NO_REASON = ("There is nothing in the logs to explain why. Try starting it from a "
             "terminal to see the error:\nsudo systemctl start openchassis-server")


class Window(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(application=app, title=TITLE)
        self.set_default_size(1320, 900)
        content = WebKit.UserContentManager()
        # The page closes the window: the owner chose Exit at the firmware
        # question, or the machine isn't supported (engine.core.gate).
        # Connected before registering, as WebKit advises.
        content.connect("script-message-received::openchassis", self._on_page_message)
        content.register_script_message_handler("openchassis", None)
        self._palette = Palette(content)
        self._palette.load()
        self._palette.watch()
        self._view = make_view(content)
        self._view.connect("notify::title", self._on_title)    # names the preset in force
        self._status = StatusPage(on_primary=self._on_primary, on_close=self.close)
        self._stack = Gtk.Stack()
        self._stack.add_named(self._view, "app")
        self._stack.add_named(self._status.widget, "status")
        self.set_child(self._stack)
        self._loaded = self._described = self._stopped = False
        self._waiting = 0
        self._action: Action | None = Action.START
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="openchassis-launch")
        self._feed = EventFeed(EVENTS, on_event=self._on_event, on_down=self._on_down,
                               retry_ms=RETRY_MS)
        self.connect("close-request", self._on_close_request)
        self._feed.open({"telemetry": "false"})              # only the changes: the page reads its own

    def _on_page_message(self, _content: WebKit.UserContentManager, value: object) -> None:
        """window.webkit.messageHandlers.openchassis.postMessage("close")."""
        if value.to_string() == "close":
            self.close()

    def _on_title(self, view: WebKit.WebView, _prop: object) -> None:
        self.set_title(view.get_title() or TITLE)

    def _on_close_request(self, _window: Gtk.Window) -> bool:
        self._feed.close()
        self._worker.shutdown(wait=False, cancel_futures=True)
        return False

    # -- following the daemon ---------------------------------------------

    def _on_event(self, _event: dict) -> None:
        """The daemon is up: its page, if it isn't shown already."""
        if self._loaded:
            return
        self._loaded, self._described, self._stopped = True, False, False
        self._stop_waiting()
        self._view.load_uri(app_url())
        self._stack.set_visible_child_name("app")

    def _on_down(self) -> None:
        """The daemon can't be reached (told again at each try while down)."""
        if self._loaded:
            # It went away under us: never leave a stale page up implying the
            # readings on screen are still live.
            self._loaded, self._stopped = False, True
        elif self._described:
            return
        self._described = True
        self._stack.set_visible_child_name("status")
        self._describe()

    def _describe(self) -> None:
        """Work out what the status page says. The health check takes a second
        or two, so it runs on the worker and the answer comes back here."""
        if self._stopped:
            self._status.set_title("OpenChassis stopped")
        self._status.busy("Checking\u2026")
        future = self._worker.submit(describe_launch)
        future.add_done_callback(lambda f: GLib.idle_add(self._described_as, f))

    def _described_as(self, future: Future[LaunchState]) -> bool:
        try:
            state = future.result()
        except Exception as e:                       # noqa: BLE001 -- incl. cancelled
            state = launch_state(LaunchReport(error=str(e)))
        self._action = state.action
        self._status.show(state)
        if self._stopped:
            self._status.set_title("OpenChassis stopped")
        return GLib.SOURCE_REMOVE

    # -- starting it ----------------------------------------------------------

    def _on_primary(self) -> None:
        if self._action is Action.REPAIR:
            self._status.busy("Repairing\u2026")
            privilege.run(privilege.repair_command(), self._repaired)
        elif self._action is Action.START:
            self._start()

    def _repaired(self, outcome: Outcome) -> None:
        if not outcome.ok:
            self._status.failed(f"The repair did not work.\n\n{outcome.error}")
            return
        self._start()

    def _start(self) -> None:
        self._status.busy("Starting\u2026")
        look_up_unit(lambda unit: privilege.run(privilege.start_command(unit.installed),
                                                self._started))

    def _started(self, outcome: Outcome) -> None:
        if not outcome.ok:
            self._status.failed(f"It could not be started.\n\n{outcome.error}")
            explain_failure(self._status.add_detail)
            return
        self._status.busy("Waiting for it to start\u2026")
        self._stop_waiting()
        self._waiting = GLib.timeout_add_seconds(START_WAIT_S, self._gave_up)

    def _gave_up(self) -> bool:
        """Asked to start, it never came up. Do not spin forever pretending."""
        self._waiting = 0
        self._status.failed("It was started but never came up.")
        explain_failure(lambda reason: self._status.add_detail(reason or NO_REASON))
        return GLib.SOURCE_REMOVE

    def _stop_waiting(self) -> None:
        if self._waiting:
            GLib.source_remove(self._waiting)
            self._waiting = 0
