<!-- SPDX-License-Identifier: MIT -->
<!--
  The app's frame: title bar over a sidebar and the section shown. It owns
  the two long-lived objects -- the daemon's replies and this browser's
  display choices -- and hands them down as props.
-->
<script lang="ts">
  import { GRAPHS, SECTIONS } from "./lib/consts";
  import { Daemon } from "./lib/daemon.svelte";
  import type { SectionId } from "./lib/models";
  import { Prefs } from "./lib/prefs.svelte";
  import { readSession } from "./lib/session";
  import { statsQuery, statsShown } from "./lib/stats";

  import Battery from "./battery/Battery.svelte";
  import Dock from "./dock/Dock.svelte";
  import { DockPage } from "./dock/dock.svelte";
  import Lighting from "./lighting/Lighting.svelte";
  import { LightingPage } from "./lighting/lighting.svelte";
  import Fans from "./fans/Fans.svelte";
  import { FansPage } from "./fans/fans.svelte";
  import Overview from "./overview/Overview.svelte";
  import Perf from "./perf/Perf.svelte";
  import { PerfPage } from "./perf/perf.svelte";
  import Settings from "./settings/Settings.svelte";
  import Banners from "./shell/Banners.svelte";
  import GateDialog from "./shell/GateDialog.svelte";
  import HealthBox from "./shell/HealthBox.svelte";
  import { LogFeed } from "./shell/logs.svelte";
  import LogPane from "./shell/LogPane.svelte";
  import Nav from "./shell/Nav.svelte";
  import StatsPane from "./shell/StatsPane.svelte";
  import TitleBar from "./shell/TitleBar.svelte";
  import VizSwitch from "./shell/VizSwitch.svelte";
  import System from "./system/System.svelte";

  // Read once, first: it clears the token from the address bar.
  const session = readSession();
  if (session.lite) document.documentElement.classList.add("lite");

  let section: SectionId = $state("overview");
  const prefs = new Prefs();
  const daemon = new Daemon(session);
  // Kept here, not in the section: the keyboard can't be read back, so what
  // was painted and picked lives only in the page, and outlives a visit.
  const lighting = new LightingPage(daemon);
  // The server's log, kept while its pane is hidden: shown again, it picks up after the last line.
  const logs = new LogFeed(daemon.client);
  let sideWidth = $state(0);
  // A page that edits keeps its draft while another section is shown.
  const fans = new FansPage(daemon);
  const dock = new DockPage(daemon);
  // The dock's section is listed while its link runs: it goes when the link does.
  $effect(() => {
    if (section === "dock" && !daemon.dockRunning) section = "overview";
  });
  const perf = new PerfPage(daemon);

  /** The Performance page's "Open" on a preset's fan profile: the profile, on the Fans page. */
  function openFans(name: string | null, cooling: string): void {
    fans.show(name, cooling);
    section = "fans";
  }
  // The GPU's figures are asked for only while one of its graphs is in view:
  // reading them can wake it. The statistics pane's figures, while it shows
  // them. The stream is opened again when either changes, and closed with the page.
  const gpu = $derived(section === "overview" && GRAPHS.some((g) => g.gpu && prefs.graphs.includes(g.id)));
  const stats = $derived(statsQuery(statsShown({ prefs: prefs.stats, offered: daemon.statsCatalog?.stats ?? [] })));
  $effect(() => {
    daemon.events.open({ gpu, stats });
  });
  $effect(() => () => { daemon.events.close(); });

  const current = $derived(SECTIONS.find((s) => s.id === section) ?? SECTIONS[0]);
</script>

<GateDialog {daemon} />
<div class="app">
  <TitleBar {daemon}><VizSwitch {prefs} /></TitleBar>
  <StatsPane {daemon} {prefs} />
  <div class="layout">
    <aside class="side" bind:clientWidth={sideWidth}>
      <Nav bind:current={section} dockRunning={daemon.dockRunning} />
      <HealthBox {daemon} />
    </aside>
    <main>
      <div class="hd"><h2>{current?.name}</h2><span class="sub">{current?.sub}</span></div>
      <div class="content">
        <Banners {daemon} />
        {#if section === "overview"}
          <Overview {daemon} {prefs} />
        {:else if section === "perf"}
          <Perf {daemon} page={perf} onOpenFans={openFans} onOpenDock={() => { section = "dock"; }} />
        {:else if section === "batt"}
          <Battery {daemon} />
        {:else if section === "light"}
          <Lighting {daemon} page={lighting} />
        {:else if section === "fans"}
          <Fans {daemon} page={fans} />
        {:else if section === "dock"}
          <Dock {daemon} page={dock} />
        {:else if section === "sys"}
          <System {daemon} />
        {:else}
          <Settings {daemon} {prefs} />
        {/if}
      </div>
    </main>
    {#if prefs.showLogs && daemon.hasToken}
      <LogPane feed={logs} {prefs} side={sideWidth} />
    {/if}
  </div>
</div>

<style>
  .app { display: flex; flex-direction: column; height: 100vh; }
  /* Between the statistics pane's two places (StatsPane's order 1 and 3). */
  .layout { flex: 1; display: flex; min-height: 0; order: 2; }
  .side {
    flex: none; width: 240px; display: flex; flex-direction: column; gap: 2px; padding: 16px 12px;
    background: color-mix(in oklab, var(--surface) 40%, transparent); border-right: 1px solid var(--border-soft);
  }
  main { flex: 1; min-width: 0; display: flex; flex-direction: column; }
  .hd { flex: none; display: flex; align-items: center; gap: 12px; padding: 16px 24px 12px; }
  .hd h2 { font-size: 18px; }
  .sub { font-size: 12px; color: var(--faint); align-self: flex-end; padding-bottom: 1px; }
  .content {
    flex: 1; overflow: auto; padding: 0 24px 28px;
    scrollbar-width: thin; scrollbar-color: var(--surface-3) transparent;
  }
  .content > :global(*) { max-width: 1120px; }
  @media (max-width: 940px) { .side { width: 64px; padding: 16px 8px; } }
  @media (max-width: 720px) { .hd, .content { padding-left: 16px; padding-right: 16px; } }
</style>
