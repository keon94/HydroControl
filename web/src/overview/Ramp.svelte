<!-- SPDX-License-Identifier: MIT -->
<!-- A reading as a column of segments, lit from the bottom. -->
<script lang="ts">
  import type { Reading } from "../lib/models";
  import { RAMP_N, clampUnit, colorInk, colorReading, colorSegment, formatReading } from "./gauges";

  let { reading, value }: { reading: Reading; value: number | null } = $props();

  // Top segment first: index 0 is the highest.
  const segments = Array.from({ length: RAMP_N }, (_, i) => RAMP_N - 1 - i);
  const lit = $derived(value === null ? 0 : Math.round(clampUnit(value / reading.max) * RAMP_N));
</script>

<div class="tramp">
  <div class="num" style:color={colorInk(colorReading(reading, value))}>
    {formatReading(value)}<span class="unit">{reading.unit}</span>
  </div>
  <div class="row">
    <div class="scale"><span>{reading.max}</span><span>{reading.max / 2}</span><span>0</span></div>
    <div class="col" role="img" aria-label={reading.label}>
      {#each segments as s (s)}
        <span class="step" style:background={s < lit ? colorSegment(reading, (s + 0.5) / RAMP_N) : null}></span>
      {/each}
    </div>
  </div>
  <div class="g-label">{reading.label}</div>
</div>

<style>
  .tramp { display: flex; flex-direction: column; align-items: center; gap: 8px; }
  .num { font: 500 30px/1 var(--font-mono); font-variant-numeric: tabular-nums; transition: color 0.3s; }
  .unit { font-size: 12px; color: var(--faint); margin-left: 2px; font-weight: 400; }
  .row { display: flex; align-items: stretch; gap: 8px; }
  .scale {
    display: flex; flex-direction: column; justify-content: space-between; text-align: right;
    font: 400 11px var(--font-mono); color: var(--faint); padding: 1px 0;
  }
  .col { display: flex; flex-direction: column; gap: 2px; }
  .step { width: 44px; height: 7px; border-radius: 2px; background: var(--surface-2); transition: background 0.3s; }
</style>
