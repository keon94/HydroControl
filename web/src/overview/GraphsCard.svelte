<!-- SPDX-License-Identifier: MIT -->
<!--
  The Overview's graphs: a pill per figure to turn its graph on or off,
  then the graphs that are on, one column, two where there's room.
-->
<script lang="ts">
  import { GRAPHS } from "../lib/consts";
  import type { Daemon } from "../lib/daemon.svelte";
  import { readFigure } from "../lib/models";
  import type { Prefs } from "../lib/prefs.svelte";
  import { describeSpan } from "./charts";

  import GraphTile from "./GraphTile.svelte";

  let { daemon, prefs }: { daemon: Daemon; prefs: Prefs } = $props();

  const shown = $derived(GRAPHS.filter((g) => prefs.graphs.includes(g.id)));
  const gpuAsleep = $derived(!!daemon.tel.gpu_state && daemon.tel.gpu_state !== "active");
</script>

<div class="card">
  <div class="row"><div class="kick">Graphs</div><span class="lbl">{describeSpan(daemon.sampleMs)}</span></div>
  <div class="seg wrap">
    {#each GRAPHS as g (g.id)}
      <button aria-pressed={prefs.graphs.includes(g.id)} onclick={() => { prefs.toggleGraph(g.id); }}>{g.name}</button>
    {/each}
  </div>
  {#if shown.some((g) => g.gpu)}
    <div class="lbl">The GPU's figures are read only while it's awake: asking would wake it. Reading them every
      second can keep it from going back to sleep, so turn its graphs off on battery.</div>
  {/if}
</div>
<div class="wrap-graphs">
  <div class="graphs">
    {#each shown as g (g.id)}
      <GraphTile graph={g} readings={daemon.history[g.key] ?? []} now={readFigure(daemon.tel, g.key)}
        asleep={!!g.gpu && gpuAsleep} style={prefs.viz} />
    {/each}
  </div>
</div>

<style>
  .card { margin-top: var(--space-4); }
  .seg { margin-top: var(--space-2); }
  .wrap-graphs { container-type: inline-size; margin-top: var(--space-4); }
  .graphs { display: grid; gap: 12px; grid-template-columns: 1fr; }
  @container (min-width: 760px) { .graphs { grid-template-columns: 1fr 1fr; } }
</style>
