<!-- SPDX-License-Identifier: MIT -->
<!-- A reading as a ring of segments, lit up to its value. -->
<script lang="ts">
  import type { Reading } from "../lib/models";
  import { RADIAL_N, RADIAL_R, clampUnit, colorInk, colorReading, colorSegment, formatReading, listRadialArcs } from "./gauges";

  let { reading, value }: { reading: Reading; value: number | null } = $props();

  const arcs = listRadialArcs();
  const fraction = $derived(value === null ? 0 : clampUnit(value / reading.max));

  /** Segment `i`'s colour: lit while its middle is under the value. */
  function colorAt(i: number): string {
    const middle = (i + 0.5) / RADIAL_N;
    return value !== null && middle <= fraction ? colorSegment(reading, middle) : "var(--surface-2)";
  }
</script>

<div class="gauge">
  <svg width="152" height="152" viewBox="-64 -64 128 128" aria-hidden="true">
    <circle cx="0" cy="0" r={RADIAL_R} fill="none" stroke="var(--border-soft)" stroke-width="1" />
    {#each arcs as d, i (i)}
      <path {d} fill="none" stroke={colorAt(i)} stroke-width="8.5" stroke-linecap="round" />
    {/each}
    <text class="value" x="0" y="-2" fill={colorInk(colorReading(reading, value))}>{formatReading(value)}</text>
    <text class="unit" x="0" y="15">{reading.unit}</text>
  </svg>
  <div class="g-label">{reading.label}</div>
</div>

<style>
  .gauge { display: flex; flex-direction: column; align-items: center; gap: 4px; }
  svg { display: block; }
  path, text { transition: stroke 0.3s, fill 0.3s; }
  text { font-family: var(--font-mono); text-anchor: middle; }
  .value { font-size: 32px; font-weight: 500; letter-spacing: -0.02em; }
  .unit { fill: var(--faint); font-size: 11px; }
</style>
