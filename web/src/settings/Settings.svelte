<!-- SPDX-License-Identifier: MIT -->
<!--
  This app's own settings: the log pane, the statistics pane (both kept in
  this browser) and how often the daemon reads its sources.
-->
<script lang="ts">
  import { LOG_MAX } from "../lib/consts";
  import Switch from "../lib/controls/Switch.svelte";
  import type { Daemon } from "../lib/daemon.svelte";
  import type { Prefs } from "../lib/prefs.svelte";
  import MonitoringCard from "./MonitoringCard.svelte";
  import type { MonitorSourceId } from "./settings";
  import { SettingsPage } from "./settings.svelte";
  import StatsCard from "./StatsCard.svelte";

  let { daemon, prefs }: { daemon: Daemon; prefs: Prefs } = $props();

  const page = $derived(new SettingsPage(daemon));
</script>

<div class="cards">
  <div class="card">
    <div class="row">
      <div>
        <div class="name">Show logs</div>
        <div class="lbl">The server's log in a pane on the right: the last {LOG_MAX} lines it kept, then each new one
          as it's written. Search looks back through all of them.</div>
      </div>
      <Switch on={prefs.showLogs && daemon.hasToken} label="Show logs" disabled={!daemon.hasToken}
        onflip={(on: boolean) => { prefs.setShowLogs(on); }} />
    </div>
    {#if !daemon.hasToken}
      <div class="lbl">The log needs the HydroControl app window: this page was opened without its token.</div>
    {/if}
  </div>
  <StatsCard {prefs} catalog={daemon.statsCatalog} />
  <MonitoringCard monitoring={daemon.reply?.monitoring ?? null} notice={page.notice} readOnly={daemon.readOnly}
    onset={(args: { source: MonitorSourceId; ms: number }) => page.setMonitoring(args)} />
</div>

<style>
  .cards { display: flex; flex-direction: column; gap: 16px; }
  .name { font-size: 13px; }
</style>
