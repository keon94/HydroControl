<!-- SPDX-License-Identifier: MIT -->
<!-- How the readings are drawn: gauge, bars, ramp or radial. -->
<script lang="ts">
  import { VIZ } from "../lib/consts";
  import type { Prefs } from "../lib/prefs.svelte";
  import Icon from "../lib/controls/Icon.svelte";

  let { prefs }: { prefs: Prefs } = $props();
</script>

<div class="viz-switch" role="group" aria-label="Reading style">
  {#each VIZ as v (v.id)}
    <button class="viz-btn" title={v.title} aria-pressed={prefs.viz === v.id} onclick={() => { prefs.pickViz(v.id); }}>
      <Icon icon={v.icon} /><span class="viz-label">{v.name}</span>
    </button>
  {/each}
</div>

<style>
  .viz-switch {
    display: flex; align-items: center; gap: 2px; padding: 2px; margin-left: auto; flex: none;
    border-radius: var(--radius-sm); background: var(--surface-2); border: 1px solid var(--border-soft);
  }
  .viz-btn {
    display: inline-flex; align-items: center; gap: 8px; height: 24px; padding: 0 8px; border: 0;
    border-radius: 6px; background: none; cursor: pointer; font: 400 12px var(--font-body); color: var(--muted);
    transition: background 0.14s, color 0.14s;
  }
  .viz-btn :global(svg) { width: 16px; height: 16px; flex: none; }
  .viz-btn:hover { color: var(--fg); }
  .viz-btn[aria-pressed="true"] { background: var(--surface-3); color: var(--fg); box-shadow: 0 0 0 1px var(--border); }
  @media (max-width: 1260px) { .viz-label { display: none; } }
</style>
