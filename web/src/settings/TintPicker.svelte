<!-- SPDX-License-Identifier: MIT -->
<!-- A statistics group's colour: a swatch each, Plain first. -->
<script lang="ts">
  import { STAT_COLORS } from "../lib/consts";

  let { group, current, onpick }: { group: string; current: string; onpick: (color: string) => void } = $props();
</script>

<div class="tints" role="group" aria-label="{group} colour">
  {#each STAT_COLORS as c (c.id)}
    <button class="tint" title={c.name} aria-label={c.name} aria-pressed={current === c.id} style:--tint={c.hex}
      onclick={() => { onpick(c.id); }}></button>
  {/each}
</div>

<style>
  .tints { display: flex; flex-wrap: wrap; gap: 6px; }
  .tint {
    width: 20px; height: 20px; padding: 0; border-radius: 50%; cursor: pointer;
    border: 1px solid var(--border); background: color-mix(in oklab, var(--tint, var(--surface-2)) 55%, var(--surface));
  }
  .tint[aria-pressed="true"] { outline: 2px solid var(--fg); outline-offset: 2px; }
  .tint:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
</style>
