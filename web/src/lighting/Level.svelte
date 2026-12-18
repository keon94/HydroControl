<!-- SPDX-License-Identifier: MIT -->
<!--
  A light's level on its slider, with the figure beside its name following
  the drag. The level is picked when let go of (`onset`); nothing is sent
  from here. `ends` labels the slider's two ends.
-->
<script lang="ts">
  import Range from "../lib/controls/Range.svelte";

  let { name, value, min = 0, max, ends, onset }: {
    name: string; value: number; min?: number; max: number; ends?: readonly [string, string];
    onset: (value: number) => void;
  } = $props();

  let moved: number | null = $state(null);
</script>

<div>
  <div class="row"><span class="lbl">{name}</span><span class="kv">{moved ?? value} / {max}</span></div>
  <Range {value} {min} {max} label={name} oninput={(v: number) => { moved = v; }}
    onchange={(v: number) => { moved = null; onset(v); }} />
  {#if ends}<div class="hint"><span>{ends[0]}</span><span>{ends[1]}</span></div>{/if}
</div>

<style>
  .hint { display: flex; justify-content: space-between; font-size: 11px; color: var(--color-neutral-500); margin-top: 8px; }
</style>
