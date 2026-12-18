<!-- SPDX-License-Identifier: MIT -->
<!--
  The statistics pane's choices: on or off, top or bottom, and per group
  its colour and which of its figures show.
-->
<script lang="ts">
  import type { StatsCatalog } from "$client";
  import Segmented from "../lib/controls/Segmented.svelte";
  import Switch from "../lib/controls/Switch.svelte";
  import type { Prefs } from "../lib/prefs.svelte";
  import { statsOn, statsShown } from "../lib/stats";
  import { readsGpu, STATS_PLACES } from "./settings";
  import TintPicker from "./TintPicker.svelte";

  let { prefs, catalog }: { prefs: Prefs; catalog: StatsCatalog | null } = $props();

  const offered = $derived(catalog?.stats ?? []);
  const on = $derived(statsOn({ prefs: prefs.stats, offered }));
  const gpu = $derived(readsGpu(statsShown({ prefs: prefs.stats, offered })));
</script>

<div class="card">
  <div class="row">
    <div>
      <div class="name">Statistics pane</div>
      <div class="lbl">Live figures in a strip on every page, above or below it.</div>
    </div>
    <Switch on={prefs.stats.on} label="Statistics pane" onflip={(v: boolean) => { prefs.showStats(v); }} />
  </div>
  {#if prefs.stats.on}
    <Segmented choices={STATS_PLACES} value={prefs.stats.pos} label="Where the pane sits"
      onpick={(id: string) => { prefs.placeStats(id === "bottom" ? "bottom" : "top"); }} />
    {#each catalog?.groups ?? [] as group (group)}
      <div>
        <div class="row">
          <div class="lbl">{group}</div>
          <TintPicker {group} current={prefs.stats.colors[group] ?? "plain"}
            onpick={(color: string) => { prefs.tintStats(group, color); }} />
        </div>
        <div class="seg wrap" role="group" aria-label={group}>
          {#each offered.filter((s) => s.group === group) as s (s.id)}
            <button aria-pressed={on.includes(s.id)} onclick={() => { prefs.toggleStat(s.id, offered); }}>{s.label}</button>
          {/each}
        </div>
      </div>
    {/each}
    {#if gpu}
      <div class="lbl">The GPU's clocks and load are read only while it's awake; reading them often can keep it from
        going back to sleep.</div>
    {/if}
  {/if}
</div>

<style>
  .name { font-size: 13px; }
  .seg.wrap { margin-top: var(--space-2); }
</style>
