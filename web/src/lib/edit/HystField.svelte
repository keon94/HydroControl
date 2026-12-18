<!-- SPDX-License-Identifier: MIT -->
<!--
  The hysteresis under a curve: how far the temperature falls before the
  curve steps back down. The figure follows the drag; `onset` is the value
  let go of (the slider never rewrites itself while moved: Range.svelte).
-->
<script lang="ts">
  import Range from "../controls/Range.svelte";

  let { value, min, max, disabled = false, onset }: {
    value: number; min: number; max: number; disabled?: boolean; onset: (n: number) => void;
  } = $props();

  let moved: number | null = $state(null);
</script>

<div class="lbl hyst">
  Hysteresis: steps back down only once the temperature is <b>{moved ?? value} °C</b> below where it stepped up.
</div>
<Range {value} {min} {max} {disabled} label="Hysteresis"
  oninput={(v: number) => { moved = v; }} onchange={(v: number) => { moved = null; onset(v); }} />

<style>
  .hyst { margin-top: var(--space-3); }
  b { color: var(--fg); font-weight: 500; }
</style>
