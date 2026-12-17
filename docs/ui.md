# UI principles

These rules are for the interface, whatever renders it: the browser page, the
desktop window, or a shell widget. They come from the brief the original
frontend was designed against. The parts specific to one machine and to that one
prototype have been dropped, and these remain. The UI split into
`ui/{client,common,web,app}` (migration step 6) should keep them.

## Show the hardware, and show drift

**Almost nothing this app configures survives a reboot.** The EC keeps most
settings in volatile memory, and a daemon re-applies them at boot (DESIGN.md §5).

So there are two truths: what the user asked for (the saved profile) and what
the hardware is doing right now. They can disagree, and when they do, the user
needs to see it. A panel that shows a stored preference as if it were live state
will confidently display one mode while the hardware sits in another.

Show live state as primary. Mark it when it differs from the saved profile, and
offer a one-click re-apply. Re-apply does not change the profile; a user
changing a control does.

A control that cannot take effect yet should look unavailable and say why. It
must not silently do nothing. For example, a limit that needs a mode armed first
is unavailable until it is armed.

A machine that is only partly supported says so. Controls this model may not
operate are hidden or read-only, not offered and then refused.

## States to design for

The app talks to hardware through a privileged daemon, which will not always be
healthy.

| State | What the user should see |
|---|---|
| **Normal** | Live values, everything interactive |
| **Daemon not running** | Clear and actionable, because the daemon is what applies settings. Offer to start it. Telemetry is unavailable. |
| **Kernel module not loaded** | Most controls are unavailable. This is distinct from the daemon being down, and the message says which. |
| **Settings drifted** | The hardware differs from the saved profile (typical after a reboot, before the daemon runs). Show both and offer re-apply. |
| **Applying** | EC writes take up to a second and some need a verify read. Show a brief pending state, so the UI never looks frozen. |
| **Write rejected** | Some writes are silently ignored by the hardware, and the daemon verifies by reading back. Surface a genuine failure rather than showing success. |
| **Read-only** | The client cannot read the API token. Show values and disable changes, with the reason. |

Error copy says what happened and what to do. No apologies, no vagueness.

## Tone

This is a utility for people who reverse-engineer their own laptops. It should
feel **precise and instrumented**: real numbers, live data, nothing rounded
away. It should be closer to a well-made diagnostic tool than a consumer
settings app.

Avoid marketing language and gamer aesthetics (RGB gradients everywhere, angular
panels, "BEAST MODE"). Avoid oversized empty hero areas, and don't hide numbers
behind vague labels.

Favour:
- legible data density;
- monospace for numeric readouts;
- restraint in colour, so that a status colour actually means something;
- charts that reward looking at them.

Temperature and power over a rolling window tell more than instantaneous numbers.

Status colours are fixed and never themed (see the matugen note in HANDOFF.md).
A wallpaper must not decide what "danger" looks like on a panel whose controls
can overheat a machine.

## Honest labels

Name things by what they do, as measured, not by what the vendor implies. For
example, one machine's charging modes were never shown to cap charge, so they are
described as usage patterns and never as percentage caps.

Offer only the inputs the hardware accepts. Keyboard effects take a palette
index, not RGB, so a colour wheel there would offer colours that do not work.

When two settings cannot both be on, present one choice, not two switches that
can reach an invalid state. AC auto-boot and USB powershare are one three-way
choice.

Say where a figure comes from when it isn't measured. The cooler reports
nothing back, so the statistics pane shows its fan and pump as what the
service last set, and says so.

## Editing presets and profiles

A page that edits named settings (presets on Performance, fan profiles on
Fans, dock profiles on Cooling Dock) edits one at a time, and never the
machine directly:

- A click picks the preset or profile to show; nothing is written.
- A change goes to a draft of it. Picking another, or another cooling,
  drops the draft, and the page says so.
- A bar fixed to the bottom of the page holds **Undo**, **Save** and, for
  presets, **Apply now**. Save writes the draft into one of the user's own
  (the machine's own can't change). Apply now puts the preset shown in
  force, saved or not, until an event set to put another in force happens;
  its tooltip names those events. A button that can't be used now is
  disabled, and its tooltip says why.
- Fan and dock profiles have no Apply: the preset in force names which is
  in force. Saving the one in force writes it at once, and the page says
  so. A shortcut opens the profile the running preset names, to see a
  change take effect. The Fans page shows one cooling's profiles at a
  time: air's and the dock's are separate lists.
- A right-click, or the menu key, on one opens **Add**, **Rename** and
  **Delete**. Rename and Delete are offered only on the user's own, and
  Delete takes a second click. A new one is added before it is edited, not
  named after an edit.

A preset's fan and dock profile follow the saved preset: Apply on a draft
that changes them is disabled until it is saved. On the dock page, System
and Custom for the fan and the pump are part of the dock profile shown.

## The tray icon

The tray icon is the app at a glance, not a second app: its tooltip shows
the figures the Statistics pane shows, worded the same, and its menu does
the few things worth a click from the panel (open the app, put a preset in
force, pick the figures). The panel draws the menu; the icon has no window.

- The preset running is a disabled entry, read only, as it is everywhere
  but the Performance page.
- A mode the firmware refuses on the power source in use is greyed, with
  why in its label: a menu entry has no tooltip.
- A preset that can't be put in force says why in a notification; one that
  is gets the service's own.

## The per-key keyboard editor

Its layout is a fixed unit grid that is never stretched (1u is one keycap,
roughly square). The geometry lives in the code, not here.

- **Interaction:**
  - click to select and paint;
  - Shift+click to multi-select;
  - Alt+click to select a row;
  - drag a rectangle;
  - Ctrl+A to select all;
  - Esc to clear.
- **Selection and colour are two different visual jobs.** A key painted near-black
  or near-white must still show clearly whether it is selected. Use an outline
  or ring that reads against any fill, not a tint.
- Legends stay readable on any key colour.
