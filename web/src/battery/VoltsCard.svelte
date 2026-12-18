<!-- SPDX-License-Identifier: MIT -->
<!--
  Volts per cell against the two limits: the fill is what the cells hold,
  the first mark where charging stops, the last what the pack is rated for.
-->
<script lang="ts">
  import type { Telemetry } from "$client";
  import { figure, VOLTS, voltsNote, voltsPosition } from "./battery";

  let { tel }: { tel: Telemetry } = $props();

  const volts = $derived(tel.volts_per_cell ?? null);
  const over = $derived(volts !== null && volts > VOLTS.ceiling + 0.005);
</script>

<div class="card">
  <div class="row"><div class="kick">Volts per cell</div><span class="kv">{figure(volts, 3)} V</span></div>
  <div class="vbar">
    <i class:over style:width="{volts === null ? 0 : voltsPosition(volts)}%"></i>
    <u style:left="{voltsPosition(VOLTS.ceiling)}%" title="charge stops here"></u>
    <u class="rating" title="what the pack is rated for"></u>
  </div>
  <div class="vscale">
    <span>{VOLTS.min.toFixed(2)}</span><span>ceiling {VOLTS.ceiling}</span><span>rated {VOLTS.rated.toFixed(3)}</span>
  </div>
  <div class="lbl">Measured, not derived. Charging stops at the ceiling marker; the pack is rated to the one on the right.</div>
  {#if voltsNote(tel)}<div class="lbl">{voltsNote(tel)}</div>{/if}
</div>

<style>
  .vbar {
    position: relative; height: 12px; border-radius: 6px; background: var(--color-neutral-900);
    margin: var(--space-2) 0 var(--space-3);
  }
  .vbar i {
    display: block; height: 100%; border-radius: 6px; background: var(--meter); transition: width 0.4s var(--ease);
  }
  .vbar i.over { background: var(--warn); }
  .vbar u {
    position: absolute; top: -3px; bottom: -3px; width: 2px; text-decoration: none;
    background: var(--fg); opacity: 0.55;
  }
  .vbar u.rating { left: calc(100% - 2px); background: var(--danger); opacity: 0.75; }
  .vscale { display: flex; justify-content: space-between; font-size: 11px; color: var(--color-neutral-400); }
</style>
