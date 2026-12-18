# web/ — the page

The app's interface: a Svelte 5 + TypeScript page the daemon serves. It is
moving over from the old single-file page one section at a time:

| Path | What it is | Served at |
|---|---|---|
| `legacy/index.html` | the old page, plain JavaScript in one file | `/` (the window opens this) |
| `src/`, `index.html` | the new page's source | — |
| `dist/` | the new page, built from `src/` (committed) | `/next/` |
| `client/` | the TypeScript API client, generated from the daemon's routes | — |

When every section has moved, `/` serves `dist/` and `legacy/` is deleted.

## How it fits together

There is still one server. `vite build` turns `src/` into plain files in
`dist/` (an `index.html`, one `.js`, one `.css`), and the daemon serves them
the way it always served the old page (`hydroc/server/app.py`). Node and
npm are needed to *build* the page, never to run it.

```
src/*.svelte, src/**/*.ts ──vite build──▶ dist/ ──hydroc-server──▶ the window, a browser
api/openapi.json ──openapi-ts──▶ client/ ──imported as $client──▶ src/
```

`dist/` is committed, so a checkout or a bundle without node still has the
page. The build writes `dist/source.json`, a hash of everything it was made
from (`build/source-stamp.ts`); `tests/ui/test_web_build.py` recomputes it, so
a source changed without a rebuild fails the suite rather than ship a stale
page.

## Commands

All from `web/`, as yourself (never root; `make web` from the top does the
first two):

```sh
npm ci            # install the toolchain into node_modules/ (exactly the lockfile)
npm run verify    # type-check, lint, test, build: what make web runs
npm test          # just the tests (Vitest), *.test.ts next to the code they test
npm run dev       # a dev server on http://127.0.0.1:5173 that rebuilds as you edit
```

The dev server serves `src/` straight from disk and forwards `/api` to the
daemon on 8781 (`vite.config.ts`, `server.proxy`), so it shows the real
machine. Opened in a browser it has no token, so it's read-only, as the
banner says.

## Svelte in five minutes

A `.svelte` file is a component: a `<script lang="ts">`, markup, and a
`<style>` that applies to that component only (Svelte renames its classes,
so `.card` in one file can't leak into another). The global styles every
component shares — the theme's colours and `.card`, `.row`, `.kv`... — are in
`src/app.css`.

Svelte compiles each component to JavaScript that updates exactly the parts
of the page that depend on what changed. What it watches is marked with
*runes*, the `$` functions:

| Rune | Meaning | Example here |
|---|---|---|
| `$state(v)` | a value that, when assigned, redraws what reads it | `section` in `App.svelte` |
| `$state.raw(v)` | the same, watched only when replaced whole (cheaper for API replies) | `tel` in `lib/daemon.svelte.ts` |
| `$derived(expr)` | a value computed from others, recomputed when they change | `running` in `shell/TitleBar.svelte` |
| `$props()` | what the parent passed in | every component |
| `$bindable()` | a prop the child may write back (`bind:current={section}`) | `shell/Nav.svelte` |

Runes also work in a `.svelte.ts` file, which is how state lives outside
components: `lib/daemon.svelte.ts` is a class whose fields are `$state`, so
when the poll assigns `daemon.tel = data`, every reading on screen that read
`daemon.tel` redraws, and nothing else does. That replaces the old page's
`render()`, which rebuilt the whole section from strings every time.

In markup, `{expr}` prints a value, `{#if}` / `{#each list as x (key)}` /
`{#key value}` shape it, `onclick={fn}` handles events, `style:width={...}`
sets one style, and `class:bad={cond}` toggles a class. A component is a
value: `Overview.svelte` picks the reading style's component from a table
(`GAUGES[prefs.viz]`) and draws it as `<Gauge ... />`.

## Talking to the daemon

`client/` is generated from the daemon's OpenAPI document (`make clients`):
a function per route (`systemTelemetry`, `performancePresets`...) and a type
per shape (`Telemetry`, `StateReply`...). The page uses those types as they
are; there is no translation layer. `lib/api.ts` makes the page's client: it
adds the token header to every change, and notices when the daemon refuses
one for want of it. Every call passes that client (`{ client }`).

### Being told, not asking

The page asks on no timer. It keeps one stream open, `GET /api/events`
(Server-Sent Events: a response that never ends, one event per blank-line
separated block), and the daemon says when there is something to say:

```
data: {"kind":"changed","topics":["system","performance",...],"cause":"connected"}

data: {"kind":"telemetry","telemetry":{"package_w":19.8,...}}

data: {"kind":"changed","topics":["fans","system"],"cause":"POST /api/fan"}
```

The generated `eventsStream` reads it, typed: each event is a union told
apart by `kind`, so `if (event.kind === "telemetry")` narrows it to the
readings. Two pieces in `lib/` sit on it:

- `stream.svelte.ts` (`EventStream`) keeps the stream open, opens it again
  for a new query (the GPU's graphs shown or hidden) or after the daemon
  went away, and holds `offline` as a rune.
- `dispatch.ts` (`Dispatcher`) is the fan-out: `on(kind, handler)` and
  `onChanged(topics, handler)`, each returning its undo. A section follows
  its own parts with an `$effect`, whose cleanup is that undo:

  ```ts
  $effect(() => daemon.events.onChanged(["fans"], () => { void load(); }));
  ```

  It fetches its data once on connecting (everything has changed then),
  and again only when the daemon says its part changed.

How often the readings come is not the page's to choose: it is the
interval picked in Settings (`POST /api/monitoring`), the daemon's own
sampling, shared by every client.

The token and `lite` arrive in the URL fragment from the desktop window
(`desktop/window/view.py`); `lib/session.ts` reads them once and clears the
address bar.

## Layout of src/

```
main.ts            mounts App into index.html's #app
App.svelte         the frame: title bar, sidebar, the section shown
app.css            theme tokens and the shared classes
lib/               no markup: records, tables, the API, state
  models.ts        the page's own records (its models.py)
  consts.ts        the fixed tables: sections, graphs, readings, thresholds
  session.ts       the token and lite flag from the window
  api.ts           the generated client, set up for this page
  stream.svelte.ts the daemon's event stream, kept open
  dispatch.ts      its fan-out: who wants which event
  daemon.svelte.ts the daemon's replies as reactive state, kept by the stream
  prefs.svelte.ts  display choices kept in this browser
  controls/        the inputs every section uses: Segmented, Switch, Range, Note
shell/             the frame's parts: title bar, nav, health, banners, the
                   statistics and log panes, the firmware gate
overview/          the Overview section; its geometry in gauges.ts, charts.ts
system/            the System section
battery/           the Battery section
settings/          the Settings section
```

`lib/controls/Range.svelte` is the one slider. It never sets its own
value while it's dragged: WebKit, the window's engine, takes a change as
measured from the last value script set, so a slider that rewrote itself
on input would send nothing when let go. The fill follows the drag on its
own.

A section moves as one folder like `overview/`: a component per card,
pure functions for anything computed, and nothing reaching into another
section.

## The coding rules, in TypeScript

AGENTS.md's practices carry over; where a tool can hold one, it does:

| AGENTS.md | Here | Held by |
|---|---|---|
| type hints everywhere | `strict` TypeScript, explicit return types, no `any` | `tsconfig.json`, ESLint |
| `@override` | `override` keyword required | `noImplicitOverride` |
| under 50 lines, never over 100 | functions over 100 lines fail | ESLint `max-lines-per-function` |
| files under 500 lines | files over 500 lines fail | ESLint `max-lines` |
| more than two params → named | a third parameter fails; pass an object | ESLint `max-params` |
| low cognitive complexity | complexity over 12 fails | ESLint `complexity` |
| no globals | the browser's implicit globals (`name`, `status`, `event`) fail | ESLint `no-restricted-globals` |
| dataclasses in models.py | `interface`s in `lib/models.ts` | review |
| constants in consts.py | `lib/consts.ts` | review |
| verb function names, docs on nontrivial ones | as in Python | review |
| a class with private methods | a class with `#private` members | review |
| composition over inheritance | `EventStream` holds a `Dispatcher` | review |
| no polling | the event stream; no `setInterval` on the daemon | review |

The rule that computation lives in plain `.ts` modules is what makes it
testable: `system/system.test.ts` checks the System section's functions with
no page and no daemon, as the Python tests check `hydroc/`. Vitest reuses
`vite.config.ts`, so `$client` and `$lib` resolve as they do in the build.

`npm run verify` runs all of it; `make install` runs that first.
