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

  import Battery from "./battery/Battery.svelte";
  import Lighting from "./lighting/Lighting.svelte";
  import { LightingPage } from "./lighting/lighting.svelte";
  import Overview from "./overview/Overview.svelte";
  import Banners from "./shell/Banners.svelte";
  import HealthBox from "./shell/HealthBox.svelte";
  import Nav from "./shell/Nav.svelte";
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
  // The GPU's figures are asked for only while one of its graphs is in view:
  // reading them can wake it. The stream is opened again when that changes,
  // and closed with the page.
  const gpu = $derived(section === "overview" && GRAPHS.some((g) => g.gpu && prefs.graphs.includes(g.id)));
  $effect(() => {
    daemon.events.open({ gpu });
  });
  $effect(() => () => { daemon.events.close(); });

  const current = $derived(SECTIONS.find((s) => s.id === section) ?? SECTIONS[0]);
</script>

<div class="app">
  <TitleBar {daemon}><VizSwitch {prefs} /></TitleBar>
  <div class="layout">
    <aside class="side">
      <Nav bind:current={section} dockRunning={daemon.dockRunning} />
      <HealthBox {daemon} />
    </aside>
    <main>
      <div class="hd"><h2>{current?.name}</h2><span class="sub">{current?.sub}</span></div>
      <div class="content">
        <Banners {daemon} />
        {#if section === "overview"}
          <Overview {daemon} {prefs} />
        {:else if section === "batt"}
          <Battery {daemon} />
        {:else if section === "light"}
          <Lighting {daemon} page={lighting} />
        {:else if section === "sys"}
          <System {daemon} />
        {:else}
          <div class="card">
            <div class="kick">Not moved yet</div>
            <span class="lbl">{current?.name} is still on the current page. <a href="../">Open it there</a>.</span>
          </div>
        {/if}
      </div>
    </main>
  </div>
</div>

<style>
  .app { display: flex; flex-direction: column; height: 100vh; }
  .layout { flex: 1; display: flex; min-height: 0; }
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
  a { color: var(--accent-bright); }
  @media (max-width: 940px) { .side { width: 64px; padding: 16px 8px; } }
  @media (max-width: 720px) { .hd, .content { padding-left: 16px; padding-right: 16px; } }
</style>
