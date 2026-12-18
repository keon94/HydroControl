<!-- SPDX-License-Identifier: MIT -->
<!-- A reading as a horizontal bar on a quartered scale. -->
<script lang="ts">
  import type { Reading } from "../lib/models";
  import { clampUnit, colorInk, colorReading, formatReading } from "./gauges";

  let { reading, value }: { reading: Reading; value: number | null } = $props();

  const QUARTERS = [0, 0.25, 0.5, 0.75, 1];
  const fraction = $derived(value === null ? 0 : clampUnit(value / reading.max));
  const color = $derived(colorReading(reading, value));
</script>

<div class="tbar">
  <div class="head">
    <span class="g-label">{reading.label}</span>
    <span class="num" style:color={colorInk(color)}>{formatReading(value)}<span class="unit">{reading.unit}</span></span>
  </div>
  <div class="track" role="img" aria-label={reading.label}>
    {#each QUARTERS as q (q)}<span class="tick" style:left="{q * 100}%"></span>{/each}
    <div class="fill" style:width="{(fraction * 100).toFixed(1)}%" style:background={color}>
      <span class="tip" style:background={color}></span>
    </div>
  </div>
  <div class="scale">{#each QUARTERS as q (q)}<span>{Math.round(q * reading.max)}</span>{/each}</div>
</div>

<style>
  .tbar { width: 100%; display: flex; flex-direction: column; gap: 8px; }
  .head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; }
  .num { font: 500 26px/1 var(--font-mono); font-variant-numeric: tabular-nums; transition: color 0.3s; }
  .unit { font-size: 12px; color: var(--faint); margin-left: 2px; font-weight: 400; }
  .track { position: relative; height: 12px; border-radius: 6px; background: var(--surface-2); }
  .fill {
    position: relative; height: 100%; border-radius: 6px; min-width: 12px;
    transition: width 0.4s var(--ease), background 0.3s;
  }
  .tip {
    position: absolute; right: -4px; top: 50%; transform: translateY(-50%); width: 12px; height: 12px;
    border-radius: 50%; box-shadow: 0 0 0 2px var(--bg); transition: background 0.3s;
  }
  .tick { position: absolute; top: 0; bottom: 0; width: 1px; background: rgb(0 0 0 / 0.34); }
  .scale { display: flex; justify-content: space-between; font: 400 11px var(--font-mono); color: var(--faint); }
</style>
