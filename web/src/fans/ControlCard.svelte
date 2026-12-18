<!-- SPDX-License-Identifier: MIT -->
<!--
  What's in force on the fans, and who put it there: the preset in force,
  which names a fan profile for each cooling. And the way back to the
  profile in force, when another is shown.
-->
<script lang="ts">
  import type { Fans } from "$client";

  let { fan, label, preset, system, minDuty, back, onback }: {
    fan: Fans; label: string; preset: string | null; system: boolean; minDuty: number;
    back: string | null; onback: () => void;
  } = $props();
</script>

<div class="card">
  <div class="row"><div class="kick">Fan control</div><span class="kv">{label}</span></div>
  <div class="lbl">
    The preset in force{#if preset}, <b>{preset}</b>,{/if} sets the fans: each preset names a fan profile for each
    cooling, or leaves the fans to the system, as the machine's own presets do. Choose it on the Performance
    page.{system ? " System leaves the fans to the firmware, or to other software: nothing is written here." : ""}
  </div>
  <div class="lbl">No point but the first may go below <b>{minDuty}%</b>.</div>
  {#if fan.note}<div class="lbl">{fan.note}</div>{/if}
  {#if back}
    <div><button class="btn btn-secondary" onclick={onback}>Show {back}, in force</button></div>
  {/if}
</div>

<style>
  b { color: var(--fg); font-weight: 500; }
</style>
