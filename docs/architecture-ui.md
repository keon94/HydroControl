# The UI, in diagrams

The page in `web/` (Svelte 5, TypeScript) and the desktop pieces around it.
The words behind each box are in [web/README.md](../web/README.md) and
[ui.md](ui.md); the server it talks to is in
[architecture-backend.md](architecture-backend.md).

## Who shows it

One page, served by the daemon. The window, the tray and the bar widget are
thin: none of them holds state of its own about the machine.

```mermaid
flowchart LR
  subgraph server["openchassis-server (root)"]
    dist["web/dist/<br/>served at /"]
    api["/api/* (FastAPI)"]
    events["/api/events<br/>server-sent events"]
  end

  subgraph user["the user's session"]
    window["desktop/window/<br/>GTK4 + WebKitGTK<br/>passes the token in the URL fragment"]
    browser["a browser<br/>read-only: no token"]
    page["the page (web/src)"]
    tray["desktop/tray/<br/>StatusNotifierItem over Gio"]
    widget["desktop/plugins/dms/<br/>bar widget (Quickshell)"]
  end

  window --> page
  browser --> page
  dist --> page
  page -- "$client (generated)" --> api
  events --> page
  events -- "libsoup (desktop/stream/)" --> tray
  events -- curl --> widget
  tray -- "desktop/client (generated)" --> api
```

## Inside the page

A section is a folder under `web/src/`. It imports only from `lib/`, never
from another section. Its component lays out and binds; its `.svelte.ts`
class holds its state as runes; its plain `.ts` module computes, and is
what the tests read.

```mermaid
flowchart TB
  main["main.ts"] --> app["App.svelte<br/>title bar · nav · the section shown"]

  subgraph lib["lib/ — shared by every section"]
    session["session.ts<br/>token + lite, from the fragment"]
    daemon["Daemon (daemon.svelte.ts)<br/>telemetry, state, health, presets"]
    stream["EventStream (stream.svelte.ts)<br/>the one /api/events connection"]
    dispatch["Dispatcher (dispatch.ts)<br/>on(kind) · onChanged(topics)"]
    applier["Applier (applier.svelte.ts)<br/>POST /api/apply, last outcome"]
    prefs["Prefs (prefs.svelte.ts)<br/>display choices, localStorage"]
    edit["edit/<br/>EditState · ActionBar · CurveChart · menus"]
    controls["controls/<br/>Range · Switch · Segmented"]
    models["models.ts · consts.ts"]
    client["$client — web/client/<br/>generated from api/openapi.json"]
  end

  subgraph shell["shell/"]
    shellParts["Banners · GateDialog · HealthBox ·<br/>StatsPane · LogPane · Nav · TitleBar"]
  end

  subgraph sections["sections"]
    overview["overview/"]
    perf["perf/<br/>presets, CPU, GPU, cooling"]
    fans["fans/<br/>curves, profiles"]
    dock["dock/<br/>link, curves, fill, Advanced"]
    lighting["lighting/<br/>keyboard, lightbar, dock light"]
    battery["battery/"]
    system["system/<br/>GPU mode, ICC, toggles"]
    settings["settings/"]
  end

  app --> shell & sections
  app --> session & daemon & prefs
  daemon --> stream --> dispatch
  daemon --> applier
  sections --> lib
  shell --> lib
  daemon & applier & sections --> client
```

## Being told, not asking

Nothing asks on a timer. The daemon's stream says which parts of the
machine changed, and each page fetches only those parts again.

```mermaid
sequenceDiagram
  autonumber
  participant S as server (/api/events)
  participant ES as EventStream
  participant D as Dispatcher
  participant Dm as Daemon
  participant F as FansPage (fans.svelte.ts)
  participant C as $client

  ES->>S: open the stream (with ?stats=… when the pane shows figures)
  S-->>ES: changed: all topics (on connecting)
  loop each sample
    S-->>ES: telemetry
    ES->>D: dispatch
    D->>Dm: tel = event (redraws only what reads it)
  end
  S-->>ES: changed: ["fans"], why
  ES->>D: dispatch
  D->>F: onChanged(["fans"])
  alt a draft or a name is being typed
    F->>F: keep it: no reload over unsaved work
  else
    F->>C: fansFans()
    C-->>F: the fans' state
  end
  Note over ES,S: dropped: the client reconnects.<br/>Ended by the daemon: opened again.
```

## Editing a profile

Every page that edits one thing at a time (presets, fan profiles, dock
profiles) shares `EditState` and the bottom action bar.

```mermaid
stateDiagram-v2
  [*] --> Shown: pick one
  Shown --> Draft: first edit (a copy of what's shown)
  Draft --> Draft: more edits
  Draft --> Shown: Undo
  Draft --> Shown: Save (POST, then the stream says it changed)
  Draft --> Shown: pick another (the draft is dropped, and the page says so)
  Shown --> InForce: Apply (a saved one, by its own route)
  Draft --> InForce: Apply (the draft as settings, Custom until saved)
  InForce --> Shown: the stream reports the change
```
