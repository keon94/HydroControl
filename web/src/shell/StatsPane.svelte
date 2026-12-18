<!-- SPDX-License-Identifier: MIT -->
<!--
  The statistics pane: a strip of live figures above or below every page,
  a box per group in its colour. The figures and their words are the
  server's: its catalogue, and the rows the stream brings once a sample.
-->
<script lang="ts">
  import type { Daemon } from "../lib/daemon.svelte";
  import type { Prefs } from "../lib/prefs.svelte";
  import { groupStats, statsShown, tintOf } from "../lib/stats";

  let { daemon, prefs }: { daemon: Daemon; prefs: Prefs } = $props();

  const groups = $derived(groupStats({
    groups: daemon.statsCatalog?.groups ?? [],
    shown: statsShown({ prefs: prefs.stats, offered: daemon.statsCatalog?.stats ?? [] }),
  }));
</script>

{#if groups.length}
  <div class="stats" class:bottom={prefs.stats.pos === "bottom"} role="region" aria-label="Statistics">
    {#each groups as g (g.group)}
      {@const tint = tintOf({ prefs: prefs.stats, group: g.group })}
      <div class="sgrp" class:tinted={tint !== null} style:--tint={tint}>
        <span class="sg">{g.group}</span>
        {#each g.stats as s (s.id)}
          {@const row = daemon.statRows[s.id]}
          <span class="si" title={s.why || undefined}><span class="sl">{row?.label ?? s.label}</span><b>{row?.text ?? "—"}</b></span>
        {/each}
      </div>
    {/each}
  </div>
{/if}

<style>
  /* Under the title bar, or (.bottom) under everything: the frame orders it. */
  .stats {
    flex: none; order: 1; display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px;
    padding: 6px 16px; font-size: 12px; background: var(--surface); border-bottom: 1px solid var(--border-soft);
  }
  .stats.bottom { order: 3; border-bottom: 0; border-top: 1px solid var(--border-soft); }
  .sgrp {
    display: flex; align-items: baseline; gap: 12px; padding: 3px 10px; border-radius: var(--radius-sm);
    background: var(--surface-2); border: 1px solid var(--border-soft);
  }
  .sgrp.tinted {
    background: color-mix(in oklab, var(--tint) 22%, var(--surface));
    border-color: color-mix(in oklab, var(--tint) 40%, transparent);
  }
  .sg { font-size: 11px; color: var(--faint); text-transform: uppercase; letter-spacing: 0.04em; }
  .si { display: inline-flex; align-items: baseline; gap: 5px; white-space: nowrap; }
  .sl { color: var(--muted); }
  b { font: 500 12px var(--font-mono); color: var(--fg); font-variant-numeric: tabular-nums; }
</style>
